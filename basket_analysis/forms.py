"""Configuration form for Apriori Market Basket Analysis."""

from django import forms

from core.models import Store
from datasets.models import Dataset


class AprioriConfigForm(forms.Form):
    min_support = forms.FloatField(
        min_value=0.005,
        max_value=0.95,
        initial=0.02,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.005"}),
        help_text="Share of all baskets containing an itemset (e.g., 0.02 = 2%).",
    )
    min_confidence = forms.FloatField(
        min_value=0.05,
        max_value=1.0,
        initial=0.25,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.05"}),
        help_text="Likelihood the consequent is bought when the antecedent is in the basket.",
    )
    min_lift = forms.FloatField(
        min_value=0.5,
        max_value=20.0,
        initial=1.10,
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.05"}),
        help_text="Strength over random chance (>1.0 indicates positive co-occurrence).",
    )
    max_len = forms.IntegerField(
        min_value=2,
        max_value=5,
        initial=4,
        widget=forms.NumberInput(attrs={"class": "form-control"}),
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
