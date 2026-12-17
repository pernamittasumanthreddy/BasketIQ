"""Configuration form for predictive model training."""

from django import forms

from core.models import Store
from datasets.models import Dataset


class PredictionConfigForm(forms.Form):
    ALGORITHM_CHOICES = [
        ("RandomForestClassifier", "Random Forest"),
        ("GradientBoostingClassifier", "Gradient Boosting"),
        ("LogisticRegression", "Logistic Regression"),
    ]
    algorithm = forms.ChoiceField(
        choices=ALGORITHM_CHOICES,
        initial="RandomForestClassifier",
        widget=forms.Select(attrs={"class": "form-select"}),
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
