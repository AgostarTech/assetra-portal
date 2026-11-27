from decimal import Decimal, InvalidOperation
from django import forms

from .models import (
    Asset,
    AssetDocument,
    Vehicle,
    Land,
    House,
    Stock,
    GovernmentBond,
    OtherAsset,
)


# ============================================================
# SHARED DECIMAL PARSING MIXIN
# ============================================================

class CommaDecimalMixin:
    """Parses comma-formatted numeric strings into Decimal with optional non-negative check."""

    def _parse_decimal(self, field_name, allow_negative=False):
        data = self.cleaned_data.get(field_name)
        if data in (None, ""):
            return None
        if isinstance(data, Decimal):
            value = data
        elif isinstance(data, str):
            cleaned_str = data.replace(",", "").strip()
            if not cleaned_str:
                return None
            try:
                value = Decimal(cleaned_str)
            except InvalidOperation:
                raise forms.ValidationError("Enter a valid number.")
        else:
            try:
                value = Decimal(str(data))
            except InvalidOperation:
                raise forms.ValidationError("Enter a valid number.")

        if not allow_negative and value < 0:
            raise forms.ValidationError("Value cannot be negative.")
        return value

    def _set_formatted_initial(self, field_name, decimals=2, trim_zeros=False):
        if self.instance and self.instance.pk and not self.is_bound:
            val = getattr(self.instance, field_name, None)
            if val is not None:
                fmt = f"{{:,.{decimals}f}}".format(val)
                if trim_zeros and "." in fmt:
                    fmt = fmt.rstrip("0").rstrip(".")
                self.initial[field_name] = fmt


# ============================================================
# MAIN ASSET FORM
# ============================================================

class AssetForm(CommaDecimalMixin, forms.ModelForm):
    CURRENCY_CHOICES = [
        ("TZS", "TZS - Tanzanian Shilling"),
        ("KES", "KES - Kenyan Shilling"),
        ("UGX", "UGX - Ugandan Shilling"),
        ("RWF", "RWF - Rwandan Franc"),
        ("BIF", "BIF - Burundian Franc"),
        ("USD", "USD - US Dollar ($)"),
        ("EUR", "EUR - Euro (€)"),
    ]

    currency = forms.ChoiceField(
        choices=CURRENCY_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"})
    )

    # Explicitly defined as CharField so Django doesn't block commas early
    purchase_price = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "0.00"})
    )
    current_estimated_value = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Auto-calculated if left blank"})
    )

    class Meta:
        model = Asset
        fields = [
            "name",
            "unique_reference",
            "purchase_price",
            "purchase_date",
            "current_estimated_value",
            "valuation_date",
            "currency",
            "description",
        ]

        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Asset Name"}
            ),
            "unique_reference": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Unique ID or Reference"}
            ),
            "purchase_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "valuation_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "description": forms.Textarea(
                attrs={"rows": 3, "class": "form-control", "placeholder": "Optional description..."}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["valuation_date"].required = False
        self._set_formatted_initial("purchase_price", decimals=2)
        self._set_formatted_initial("current_estimated_value", decimals=2)

    def clean_purchase_price(self):
        return self._parse_decimal("purchase_price", allow_negative=False)

    def clean_current_estimated_value(self):
        return self._parse_decimal("current_estimated_value", allow_negative=False)


# ============================================================
# VEHICLE FORM
# ============================================================

class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = [
            "registration_number",
            "make",
            "model",
            "year",
        ]
        widgets = {
            "registration_number": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., T 123 ABC"}
            ),
            "make": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Toyota, Nissan, BMW"}
            ),
            "model": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Land Cruiser, X-Trail"}
            ),
            "year": forms.NumberInput(
                attrs={"class": "form-control", "min": "1900", "max": "2030", "placeholder": "YYYY"}
            ),
        }

    def clean_year(self):
        year = self.cleaned_data.get("year")
        if year is not None and (year < 1900 or year > 2030):
            raise forms.ValidationError("Please enter a valid manufacturing year between 1900 and 2030.")
        return year


# ============================================================
# LAND FORM
# ============================================================

class LandForm(CommaDecimalMixin, forms.ModelForm):
    size = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "0.00"})
    )

    class Meta:
        model = Land
        fields = [
            "region",
            "district",
            "ward",
            "street_or_village",
            "hamlet",
            "location",
            "plot_reference",
            "size",
            "measurement_unit",
        ]
        widgets = {
            "region": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Dar es Salaam, Pwani"}
            ),
            "district": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Kinondoni, Chalinze"}
            ),
            "ward": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Mikocheni"}
            ),
            "street_or_village": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Regent Estate or Village name"}
            ),
            "hamlet": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Hamlet name (if rural)"}
            ),
            "location": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Full address or landmark description"}
            ),
            "plot_reference": forms.TextInput(attrs={"class": "form-control"}),
            "measurement_unit": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Acres, Sq Meters, Hectares"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for admin_field in ("region", "district", "ward", "street_or_village", "hamlet"):
            self.fields[admin_field].required = False
        self._set_formatted_initial("size", decimals=2)

    def clean_size(self):
        return self._parse_decimal("size", allow_negative=False)


# ============================================================
# HOUSE FORM
# ============================================================

class HouseForm(forms.ModelForm):
    class Meta:
        model = House
        fields = [
            "region",
            "district",
            "ward",
            "street_or_village",
            "hamlet",
            "location",
            "property_identification",
            "building_information",
        ]

        widgets = {
            "region": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Dar es Salaam, Arusha"}
            ),
            "district": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Ilala, Kinondoni"}
            ),
            "ward": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Masaki"}
            ),
            "street_or_village": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Street or Village name"}
            ),
            "hamlet": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Hamlet name (if rural)"}
            ),
            "location": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Full street/plot address"}
            ),
            "property_identification": forms.TextInput(attrs={"class": "form-control"}),
            "building_information": forms.Textarea(
                attrs={"rows": 3, "class": "form-control"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for admin_field in ("region", "district", "ward", "street_or_village", "hamlet"):
            self.fields[admin_field].required = False


# ============================================================
# STOCK FORM
# ============================================================

class StockForm(CommaDecimalMixin, forms.ModelForm):
    units = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "0"})
    )
    price_per_share = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "0.00"})
    )

    class Meta:
        model = Stock
        fields = [
            "share_category",
            "company",
            "ticker",
            "units",
            "price_per_share",
        ]
        widgets = {
            "share_category": forms.Select(attrs={"class": "form-select"}),
            "company": forms.TextInput(attrs={"class": "form-control"}),
            "ticker": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g., CRDB, NMB, VODA, DSE"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._set_formatted_initial("units", decimals=4, trim_zeros=True)
        self._set_formatted_initial("price_per_share", decimals=2)

    def clean_units(self):
        return self._parse_decimal("units", allow_negative=False)

    def clean_price_per_share(self):
        return self._parse_decimal("price_per_share", allow_negative=False)


# ============================================================
# GOVERNMENT BOND FORM
# ============================================================

class GovernmentBondForm(CommaDecimalMixin, forms.ModelForm):
    face_value = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "0.00"})
    )
    coupon_rate = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "0.00"})
    )

    class Meta:
        model = GovernmentBond
        fields = [
            "issuer",
            "face_value",
            "coupon_rate",
            "maturity_date",
        ]

        widgets = {
            "issuer": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g., Bank of Tanzania"}),
            "maturity_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._set_formatted_initial("face_value", decimals=2)
        self._set_formatted_initial("coupon_rate", decimals=2)

    def clean_face_value(self):
        return self._parse_decimal("face_value", allow_negative=False)

    def clean_coupon_rate(self):
        return self._parse_decimal("coupon_rate", allow_negative=False)


# ============================================================
# OTHER ASSET FORM
# ============================================================

class OtherAssetForm(forms.ModelForm):
    class Meta:
        model = OtherAsset
        fields = [
            "asset_sub_type",
            "serial_number_or_identifier",
        ]
        widgets = {
            "asset_sub_type": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g., Artwork, Machinery, Jewelry",
                }
            ),
            "serial_number_or_identifier": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Serial number or unique ID (optional)",
                }
            ),
        }
        labels = {
            "asset_sub_type": "Asset Type / Category",
            "serial_number_or_identifier": "Serial Number / Identifier",
        }


# ============================================================
# ASSET SUPPORTING DOCUMENT FORM
# ============================================================

class AssetDocumentForm(forms.ModelForm):
    class Meta:
        model = AssetDocument
        fields = [
            "title",
            "document_type",
            "file",
        ]

        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "e.g. Vehicle registration certificate",
                }
            ),
            "document_type": forms.Select(
                attrs={"class": "form-select"}
            ),
            "file": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": ".pdf,.jpg,.jpeg,.png",
                }
            ),
        }

        help_texts = {
            "file": (
                "Accepted formats: PDF, JPG, JPEG, PNG. "
                "Maximum file size: 10 MB."
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["file"].required = False
        self.fields["title"].required = False
        self.fields["document_type"].required = False

    def clean(self):
        cleaned_data = super().clean()

        uploaded_file = cleaned_data.get("file")
        title = cleaned_data.get("title")
        document_type = cleaned_data.get("document_type")

        if uploaded_file:
            if not title:
                self.add_error(
                    "title",
                    "Enter a title for the uploaded document.",
                )

            if not document_type:
                self.add_error(
                    "document_type",
                    "Select a document type.",
                )

        return cleaned_data