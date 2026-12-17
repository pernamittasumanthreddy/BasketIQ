"""Forms for CSV upload, column mapping, and synthetic dataset generation."""

from django import forms
from django.core.exceptions import ValidationError

from core.services import get_setting_value


class DatasetUploadForm(forms.Form):
    name = forms.CharField(
        max_length=160,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Q4 Specialty Grocery Baskets"}),
    )
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "Optional notes on store scope or period"}),
    )
    csv_file = forms.FileField(
        widget=forms.ClearableFileInput(attrs={"class": "form-control", "accept": ".csv,text/csv"}),
    )

    def clean_csv_file(self):
        f = self.cleaned_data["csv_file"]
        if not f.name.lower().endswith(".csv"):
            raise ValidationError("Only .csv files are supported.")
        max_mb = int(get_setting_value("max_csv_upload_mb", 25) or 25)
        if f.size > max_mb * 1024 * 1024:
            raise ValidationError(f"File exceeds the maximum allowed size of {max_mb} MB.")
        return f


class SyntheticDatasetForm(forms.Form):
    num_customers = forms.IntegerField(
        min_value=40,
        max_value=500,
        initial=160,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )
    seed = forms.IntegerField(
        min_value=1,
        max_value=99999,
        initial=42,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
    )
