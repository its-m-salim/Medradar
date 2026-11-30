from django import forms

from .models import Pharmacy


class PharmacyForm(forms.ModelForm):
    class Meta:
        model = Pharmacy
        fields = [
            "name",
            "city",
            "address",
            "phone",
            "working_hours",
            "about",
            "logo",
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Название аптеки",
            }),
            "city": forms.Select(attrs={
                "class": "form-select",
            }),
            "address": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Адрес аптеки",
            }),
            "phone": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "+992 ...",
            }),
            "working_hours": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Например, 08:00–22:00",
            }),
            "about": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Кратко расскажите об аптеке",
            }),
            "logo": forms.ClearableFileInput(attrs={
                "class": "form-control",
            }),
        }