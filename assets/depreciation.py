from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def calculate_vehicle_depreciation(
    purchase_price,
    acquisition_year,
    annual_depreciation_rate=Decimal("0.15"),
    minimum_salvage_value=None,
    currency="TZS",
):
    """
    Estimates current vehicle value using compound annual depreciation
    with a currency-appropriate minimum salvage floor.
    """
    if purchase_price is None or acquisition_year is None:
        return Decimal("0.00")

    try:
        price = purchase_price if isinstance(purchase_price, Decimal) else Decimal(str(purchase_price))
        rate = (
            annual_depreciation_rate
            if isinstance(annual_depreciation_rate, Decimal)
            else Decimal(str(annual_depreciation_rate))
        )
        acq_year = int(acquisition_year)
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0.00")

    if price <= 0:
        return Decimal("0.00")

    if minimum_salvage_value is not None:
        try:
            floor = (
                minimum_salvage_value
                if isinstance(minimum_salvage_value, Decimal)
                else Decimal(str(minimum_salvage_value))
            )
        except InvalidOperation:
            floor = Decimal("500.00")
    else:
        ccy = (currency or "TZS").strip().upper()
        default_floors = {
            "TZS": Decimal("1500000.00"),
            "KES": Decimal("65000.00"),
            "UGX": Decimal("1800000.00"),
            "RWF": Decimal("650000.00"),
            "BIF": Decimal("1400000.00"),
            "USD": Decimal("500.00"),
            "EUR": Decimal("500.00"),
        }
        floor = default_floors.get(ccy, Decimal("500.00"))

    current_year = date.today().year
    age = max(current_year - acq_year, 0)

    if age == 0:
        return max(price, floor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    depreciated_value = price * ((Decimal("1") - rate) ** age)
    return max(depreciated_value, floor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)