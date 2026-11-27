from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django.core.cache import cache
from django.db.models import Q

from .models import (
    Asset,
    ExchangeRateBenchmark,
    LandValuationBenchmark,
    VehicleMarketBenchmark,
    StockMarketPrice,
    BondMarketBenchmark,
)

# ============================================================
# FALLBACK BENCHMARKS (USED WHEN DB CATALOGS HAVE NO MATCH)
# ============================================================

# Dar es Salaam Stock Exchange (DSE) reference prices in TZS per share
DSE_REFERENCE_PRICES_TZS = {
    "AFRIPRISE": Decimal("690.00"),
    "CRDB": Decimal("2760.00"),
    "DCB": Decimal("355.00"),
    "DSE": Decimal("6350.00"),
    "EABL": Decimal("5760.00"),
    "IEACLC-ETF": Decimal("1340.00"),
    "JATU": Decimal("175.00"),
    "JHL": Decimal("8700.00"),
    "KA": Decimal("110.00"),
    "KCB": Decimal("1960.00"),
    "MBP": Decimal("1910.00"),
    "MUCOBA": Decimal("380.00"),
    "NMB": Decimal("1760.00"),
    "TBL": Decimal("9960.00"),
    "TCC": Decimal("14240.00"),
    "TOL": Decimal("1150.00"),
    "TPCC": Decimal("5390.00"),
    "TTP": Decimal("340.00"),
    "VERTEX-ETF": Decimal("310.00"),
    "VODA": Decimal("1490.00"),
    "ZAN TIMIZA ETF": Decimal("1200.00"),
    "ZAN-ETF": Decimal("1100.00"),
}

# Tanzanian vehicle seller / used-import benchmark prices in TZS (before age adjustment)
VEHICLE_BENCHMARKS_TZS = {
    ("toyota", "vitz"): Decimal("17000000.00"),
    ("toyota", "axio"): Decimal("25000000.00"),
    ("toyota", "corolla fielder"): Decimal("23000000.00"),
    ("toyota", "harrier"): Decimal("48000000.00"),
    ("toyota", "land cruiser"): Decimal("95000000.00"),
    ("honda", "fit"): Decimal("21500000.00"),
    ("suzuki", "alto"): Decimal("11000000.00"),
}

# Bank of Tanzania (BoT) Treasury bond reference price per 100 face value
BOT_BOND_PRICE_PER_100 = Decimal("102.8931")

# Fallback land benchmark rates (TZS per sqm) when DB LandValuationBenchmark has no match
FALLBACK_LAND_RATE_PER_SQM_TZS = {
    "masaki": Decimal("1800000.00"),
    "oysterbay": Decimal("1700000.00"),
    "oyster bay": Decimal("1700000.00"),
    "mikocheni": Decimal("1200000.00"),
    "msasani": Decimal("1100000.00"),
    "mbezi beach": Decimal("750000.00"),
    "sinza": Decimal("550000.00"),
    "bunju": Decimal("600000.00"),
    "kigamboni": Decimal("250000.00"),
    "kimara": Decimal("280000.00"),
    "chalinze": Decimal("45000.00"),
}

# TZS per 1 unit of foreign/regional currency
TZS_PER_CURRENCY = {
    "TZS": Decimal("1.0000"),
    "USD": Decimal("2689.3600"),
    "EUR": Decimal("2960.0000"),
    "KES": Decimal("20.5000"),
    "UGX": Decimal("0.7200"),
    "RWF": Decimal("2.0000"),
    "BIF": Decimal("0.9200"),
}

DEFAULT_SALVAGE_FLOORS = {
    "TZS": Decimal("1500000.00"),
    "KES": Decimal("65000.00"),
    "UGX": Decimal("1800000.00"),
    "RWF": Decimal("650000.00"),
    "BIF": Decimal("1400000.00"),
    "USD": Decimal("500.00"),
    "EUR": Decimal("500.00"),
}

UNIT_TO_SQM = {
    "sqm": Decimal("1"),
    "sq m": Decimal("1"),
    "sq meter": Decimal("1"),
    "sq meters": Decimal("1"),
    "square meter": Decimal("1"),
    "square meters": Decimal("1"),
    "m2": Decimal("1"),
    "m²": Decimal("1"),
    "acre": Decimal("4046.86"),
    "acres": Decimal("4046.86"),
    "hectare": Decimal("10000"),
    "hectares": Decimal("10000"),
    "ha": Decimal("10000"),
    "sqft": Decimal("0.092903"),
    "sq ft": Decimal("0.092903"),
    "sq feet": Decimal("0.092903"),
}


# ============================================================
# INTERNAL HELPERS
# ============================================================

def _to_decimal(val, default=Decimal("0")):
    if val is None or val == "":
        return default
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val).replace(",", "").strip())
    except InvalidOperation:
        return default


def _round_money(val):
    return _to_decimal(val, Decimal("0")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _to_sqm(size, measurement_unit):
    size_dec = _to_decimal(size, None)
    if size_dec is None or size_dec <= 0:
        return None
    unit = (measurement_unit or "square meters").strip().lower()
    factor = UNIT_TO_SQM.get(unit, Decimal("1"))
    return size_dec * factor


def _tzs_rate(currency_code):
    code = (currency_code or "TZS").strip().upper()
    if code == "TZS":
        return Decimal("1")

    db_rate = (
        ExchangeRateBenchmark.objects.filter(currency_code__iexact=code, is_active=True)
        .values_list("tzs_per_unit", flat=True)
        .first()
    )
    if db_rate is not None:
        rate = _to_decimal(db_rate, Decimal("1"))
    else:
        cached = cache.get(f"assetra_tzs_rate_{code}")
        if cached is not None:
            rate = _to_decimal(cached, Decimal("1"))
        else:
            rate = TZS_PER_CURRENCY.get(code, Decimal("1"))
    return rate if rate > 0 else Decimal("1")


def _from_tzs(amount_tzs, target_currency):
    return _to_decimal(amount_tzs) / _tzs_rate(target_currency)


def _to_tzs(amount, source_currency):
    return _to_decimal(amount) * _tzs_rate(source_currency)


def convert_currency(amount, from_currency, to_currency):
    amt = _to_decimal(amount, Decimal("0"))
    src = (from_currency or "TZS").strip().upper()
    dst = (to_currency or "TZS").strip().upper()
    if src == dst or amt == 0:
        return amt
    return _from_tzs(_to_tzs(amt, src), dst)


def _years_elapsed(start_date):
    if not start_date:
        return Decimal("0")
    days = max((date.today() - start_date).days, 0)
    return Decimal(days) / Decimal("365.25")


# ============================================================
# VEHICLE DEPRECIATION HELPER
# ============================================================

def calculate_vehicle_depreciation(
    purchase_price,
    acquisition_year,
    annual_depreciation_rate=Decimal("0.15"),
    minimum_salvage_value=None,
    currency="TZS",
):
    """
    Estimates depreciated vehicle value using compound annual depreciation
    with a currency-appropriate minimum salvage floor.
    """
    price = _to_decimal(purchase_price, Decimal("0"))
    rate = _to_decimal(annual_depreciation_rate, Decimal("0.15"))

    if price <= 0 or acquisition_year is None:
        return Decimal("0.00")

    try:
        acq_year = int(acquisition_year)
    except (ValueError, TypeError):
        return Decimal("0.00")

    ccy = (currency or "TZS").strip().upper()
    if minimum_salvage_value is not None:
        floor = _to_decimal(minimum_salvage_value, Decimal("500.00"))
    else:
        floor = DEFAULT_SALVAGE_FLOORS.get(ccy, Decimal("500.00"))

    age = max(date.today().year - acq_year, 0)
    if age == 0:
        return _round_money(max(price, floor))

    depreciated_value = price * ((Decimal("1") - rate) ** age)
    return _round_money(max(depreciated_value, floor))


# ============================================================
# DATABASE BENCHMARK RESOLVERS
# ============================================================

def _resolve_db_land_benchmark(land_detail):
    """
    Resolves LandValuationBenchmark from most granular level
    (Hamlet -> Street / Village -> Ward -> District -> Region) and returns
    (rate_per_sqm_tzs, growth_rate, trace_label).
    """
    if land_detail is None:
        return None, None, None

    qs = LandValuationBenchmark.objects.filter(is_active=True, country__iexact="Tanzania")

    region = (getattr(land_detail, "region", "") or "").strip()
    district = (getattr(land_detail, "district", "") or "").strip()
    ward = (getattr(land_detail, "ward", "") or "").strip()
    street_or_village = (getattr(land_detail, "street_or_village", "") or "").strip()
    hamlet = (getattr(land_detail, "hamlet", "") or "").strip()
    free_text = (getattr(land_detail, "location", "") or "").strip().lower()

    if region:
        qs = qs.filter(region__iexact=region)
    if district:
        qs = qs.filter(district__iexact=district)

    levels = [
        ("hamlet", hamlet, "Hamlet"),
        ("street_or_village", street_or_village, "Street / Village"),
        ("ward", ward, "Ward"),
        ("district", district, "District"),
        ("region", region, "Region"),
    ]

    for field_name, val, label in levels:
        if val:
            obj = (
                qs.filter(**{f"{field_name}__iexact": val})
                .order_by("-effective_date", "-updated_at")
                .first()
            )
            if obj:
                path = getattr(obj, "administrative_path", val)
                src = getattr(obj, "source_name", "Land Benchmark")
                return (
                    _to_decimal(obj.rate_per_sqm_tzs),
                    _to_decimal(getattr(obj, "annual_growth_rate", None), Decimal("0.10")),
                    f"TZ Land Benchmark [{label}: {path} | Source: {src}]",
                )

    if free_text:
        for field_name, _, label in levels:
            candidates = qs.exclude(**{field_name: ""}).order_by("-effective_date", "-updated_at")
            for obj in candidates:
                cand = (getattr(obj, field_name, "") or "").strip().lower()
                if cand and cand in free_text:
                    path = getattr(obj, "administrative_path", cand)
                    src = getattr(obj, "source_name", "Land Benchmark")
                    return (
                        _to_decimal(obj.rate_per_sqm_tzs),
                        _to_decimal(getattr(obj, "annual_growth_rate", None), Decimal("0.10")),
                        f"TZ Land Benchmark [{label}: {path} | Source: {src}]",
                    )

    return None, None, None


def _resolve_db_vehicle_benchmark(vehicle_detail):
    """
    Matches any global make + optional model/year in VehicleMarketBenchmark,
    falling back to manufacturer-wide benchmark where model is blank.
    """
    if vehicle_detail is None:
        return None

    make = (getattr(vehicle_detail, "make", "") or "").strip()
    model = (getattr(vehicle_detail, "model", "") or "").strip()
    year = getattr(vehicle_detail, "year", None)

    if not make:
        return None

    qs = VehicleMarketBenchmark.objects.filter(is_active=True, make__iexact=make)
    if year:
        qs = qs.filter(
            Q(year_from__isnull=True) | Q(year_from__lte=year),
            Q(year_to__isnull=True) | Q(year_to__gte=year),
        )

    if model:
        exact_model = qs.filter(model__iexact=model).order_by("-effective_date", "-updated_at").first()
        if exact_model:
            return exact_model

    return qs.filter(model="").order_by("-effective_date", "-updated_at").first()


def _resolve_db_bond_benchmark(bond_detail):
    """
    Matches BondMarketBenchmark by issuer and optional coupon rate,
    falling back to latest active bond quote for the issuer.
    """
    if bond_detail is None:
        return None

    issuer = (getattr(bond_detail, "issuer", "") or "Bank of Tanzania").strip()
    coupon = _to_decimal(getattr(bond_detail, "coupon_rate", None), None)

    qs = BondMarketBenchmark.objects.filter(is_active=True, issuer__icontains=issuer)
    if coupon is not None:
        exact_coupon = qs.filter(coupon_rate=coupon).order_by("-auction_date", "-updated_at").first()
        if exact_coupon:
            return exact_coupon

    return qs.order_by("-auction_date", "-updated_at").first()


# ============================================================
# MAIN ASSET ESTIMATION ENGINE
# ============================================================

def estimate_asset_with_source(asset, specific_detail=None):
    """
    Estimates current market value in `asset.currency` and returns
    (Decimal estimated_value, str source_trace) across all asset categories.
    """
    currency = (asset.currency or "TZS").strip().upper()
    purchase_price = _to_decimal(asset.purchase_price, Decimal("0"))
    years = _years_elapsed(asset.purchase_date)

    # 1. STOCKS: DB StockMarketPrice -> DSE cache -> DSE reference -> manual price_per_share
    if asset.category == Asset.CategoryChoices.STOCK and specific_detail:
        ticker = (getattr(specific_detail, "ticker", "") or "").strip().upper()
        units = _to_decimal(getattr(specific_detail, "units", None), Decimal("0"))
        detail_px = _to_decimal(getattr(specific_detail, "price_per_share", None), Decimal("0"))
        cached_px = cache.get(f"dse_price_{ticker}") if ticker else None

        db_stock = (
            StockMarketPrice.objects.filter(ticker__iexact=ticker, is_active=True).first()
            if ticker
            else None
        )

        if db_stock and units > 0:
            px_in_currency = convert_currency(db_stock.price_per_share, db_stock.currency, currency)
            source_label = (
                f"{db_stock.exchange} Catalog ({db_stock.ticker}) @ "
                f"{px_in_currency:,.2f} {currency}/share [{db_stock.source_name}]"
            )
            return _round_money(units * px_in_currency), source_label

        if cached_px is not None and units > 0:
            px_in_currency = _from_tzs(_to_decimal(cached_px), currency)
            return (
                _round_money(units * px_in_currency),
                f"DSE Live Cache ({ticker}) @ {px_in_currency:,.2f} {currency}/share",
            )

        if ticker in DSE_REFERENCE_PRICES_TZS and units > 0:
            px_in_currency = _from_tzs(DSE_REFERENCE_PRICES_TZS[ticker], currency)
            return (
                _round_money(units * px_in_currency),
                f"DSE Reference ({ticker}) @ {px_in_currency:,.2f} {currency}/share",
            )

        if detail_px > 0 and units > 0:
            return (
                _round_money(units * detail_px),
                f"Share Price ({ticker or 'Equity'}) @ {detail_px:,.2f} {currency}/share",
            )

    # 2. GOVERNMENT BONDS: DB BondMarketBenchmark -> BoT cache -> BoT reference
    if asset.category == Asset.CategoryChoices.BOND and specific_detail:
        face_val = _to_decimal(getattr(specific_detail, "face_value", None), Decimal("0"))
        base_bond_val = face_val if face_val > 0 else purchase_price

        db_bond = _resolve_db_bond_benchmark(specific_detail)
        if db_bond and base_bond_val > 0:
            price_per_100 = _to_decimal(db_bond.price_per_100, Decimal("100"))
            bond_ccy = (db_bond.currency or currency).strip().upper()
            raw_est = base_bond_val * (price_per_100 / Decimal("100"))
            est = convert_currency(raw_est, bond_ccy, currency)
            return (
                _round_money(est),
                f"{db_bond.issuer} Bond ({price_per_100}/100) [{db_bond.source_name}]",
            )

        bot_price_per_100 = _to_decimal(
            cache.get("bot_bond_price_per_100"), BOT_BOND_PRICE_PER_100
        )
        if base_bond_val > 0:
            est = base_bond_val * (bot_price_per_100 / Decimal("100"))
            return (
                _round_money(est),
                f"BoT Treasury Bond Benchmark ({bot_price_per_100} per 100 face)",
            )

    # 3. VEHICLES: DB VehicleMarketBenchmark -> TZ cache/reference -> purchase price / baseline
    if asset.category == Asset.CategoryChoices.VEHICLE and specific_detail:
        make = (getattr(specific_detail, "make", "") or "").strip()
        model = (getattr(specific_detail, "model", "") or "").strip()
        year = getattr(specific_detail, "year", None)
        ref_year = year or (asset.purchase_date.year if asset.purchase_date else date.today().year)
        age = max(date.today().year - int(ref_year), 0) if ref_year else int(years)

        db_veh = _resolve_db_vehicle_benchmark(specific_detail)
        cached_veh = (
            cache.get(f"tz_vehicle_tzs_{make.lower()}_{model.lower()}")
            if (make and model)
            else None
        )

        if db_veh:
            base_val = _from_tzs(_to_decimal(db_veh.base_market_price_tzs), currency)
            dep_rate = _to_decimal(db_veh.annual_depreciation_rate, Decimal("0.15"))
            base_src = f"{db_veh.source_name} ({make} {model})".strip()
        elif cached_veh is not None:
            base_val = _from_tzs(_to_decimal(cached_veh), currency)
            dep_rate = Decimal("0.15")
            base_src = f"TZ Vehicle Feed ({make} {model})".strip()
        elif (make.lower(), model.lower()) in VEHICLE_BENCHMARKS_TZS:
            base_val = _from_tzs(VEHICLE_BENCHMARKS_TZS[(make.lower(), model.lower())], currency)
            dep_rate = Decimal("0.15")
            base_src = f"TZ Vehicle Market ({make} {model})".strip()
        elif purchase_price > 0:
            base_val = purchase_price
            dep_rate = Decimal("0.15")
            base_src = "Vehicle Purchase Price"
        else:
            base_val = _from_tzs(Decimal("15000000.00"), currency)
            dep_rate = Decimal("0.15")
            base_src = "Default TZ Vehicle Base"

        final_val = calculate_vehicle_depreciation(
            purchase_price=base_val,
            acquisition_year=ref_year,
            annual_depreciation_rate=dep_rate,
            currency=currency,
        )
        return (
            final_val,
            f"{base_src}, {age} yr(s) @ {int(dep_rate * 100)}%/yr depreciation",
        )

    # 4. LAND: DB LandValuationBenchmark -> area fallback + size + time growth
    if asset.category == Asset.CategoryChoices.LAND and specific_detail:
        sqm = _to_sqm(
            getattr(specific_detail, "size", None),
            getattr(specific_detail, "measurement_unit", None),
        )
        rate_tzs, growth_rate, db_trace = _resolve_db_land_benchmark(specific_detail)

        if rate_tzs is None:
            loc_text = " ".join([
                str(getattr(specific_detail, "hamlet", "") or ""),
                str(getattr(specific_detail, "street_or_village", "") or ""),
                str(getattr(specific_detail, "ward", "") or ""),
                str(getattr(specific_detail, "district", "") or ""),
                str(getattr(specific_detail, "region", "") or ""),
                str(getattr(specific_detail, "location", "") or ""),
            ]).lower()

            matched_key = None
            for key in sorted(FALLBACK_LAND_RATE_PER_SQM_TZS.keys(), key=len, reverse=True):
                if key in loc_text:
                    matched_key = key
                    break

            if matched_key:
                rate_tzs = FALLBACK_LAND_RATE_PER_SQM_TZS[matched_key]
                growth_rate = Decimal("0.12") if matched_key != "chalinze" else Decimal("0.10")
                db_trace = f"TZ Area Fallback [{matched_key.title()} @ {rate_tzs:,.0f} TZS/sqm]"
            else:
                growth_rate = Decimal("0.10")
                db_trace = "Land Time Growth"

        time_est = (
            purchase_price * ((Decimal("1") + (growth_rate or Decimal("0.10"))) ** years)
            if purchase_price > 0
            else Decimal("0")
        )

        if rate_tzs and rate_tzs > 0 and sqm:
            market_est = _from_tzs(rate_tzs * sqm, currency)
            if time_est <= 0:
                return _round_money(market_est), f"{db_trace} ({sqm:,.1f} sqm)"
            blended = (market_est * Decimal("0.70")) + (time_est * Decimal("0.30"))
            return (
                _round_money(max(blended, market_est * Decimal("0.50"))),
                f"{db_trace} ({sqm:,.1f} sqm, blended)",
            )

        if time_est > 0:
            return _round_money(time_est), f"{db_trace} ({years:.1f} yrs)"

    # 5. HOUSES & OTHER ASSETS: Time appreciation from purchase price
    growth_by_cat = {
        Asset.CategoryChoices.HOUSE: Decimal("0.08"),
        Asset.CategoryChoices.BOND: Decimal("0.06"),
        Asset.CategoryChoices.STOCK: Decimal("0.09"),
        Asset.CategoryChoices.OTHER: Decimal("0.03"),
    }
    rate = growth_by_cat.get(asset.category, Decimal("0.05"))
    if purchase_price > 0:
        est = purchase_price * ((Decimal("1") + rate) ** years)
        return _round_money(est), f"Purchase Price + {int(rate * 100)}%/yr over {years:.1f} yrs"

    return Decimal("0.00"), f"No Valuation Basis ({currency})"


def estimate_asset_value(asset, specific_detail=None):
    """Backward-compatible wrapper returning only the Decimal value."""
    value, _ = estimate_asset_with_source(asset, specific_detail)
    return value