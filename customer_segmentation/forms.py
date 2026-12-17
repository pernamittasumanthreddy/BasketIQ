"""Configuration form for K-Means customer segmentation."""

from django import forms

from core.models import Store
from datasets.models import Dataset


class SegmentationConfigForm(forms.Form):
    n_clusters = forms.IntegerField(
        min_value=2,
        max_value=8,
        initial=4,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
        help_text="Number of K-Means customer clusters to discover (2-8).",
    )
    dataset = forms.ModelChoiceField(
        queryset=Dataset.objects.filter(status=Dataset.Status.PROCESSED),
        required=False,
        empty_label="All Processed Datasets",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    store = forms.ModelChoiceField(
        queryset=Store.objects.filter(is_active=True),
        required=False,
        empty_label="All Stores",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
