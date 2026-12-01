from django import forms
from decimal import Decimal
from .models import *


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

class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ['name', 'active_substance', 'form', 'dosage', 'manufacturer', 'needs_prescription', 'image']


class StockForm(forms.ModelForm):
    class Meta:
        model = Stock
        fields = ['medicine', 'price', 'quantity']



class NewStockForm(forms.Form):
    name = forms.CharField(label = "Название", max_length = 150)
    active_substance = forms.CharField(label = "Действующее вещество", max_length = 150)
    form = forms.ChoiceField(
        label="Форма",
        choices=Medicine._meta.get_field("form").choices,
    )
    dosage = forms.CharField(label = "Дозировка", max_length = 50, required=False)
    manufacturer = forms.CharField(label="Производитель", max_length=100, required=False)
    needs_prescription = forms.BooleanField(label="Нужен рецепт", required=False)
    image = forms.ImageField(label="Фото", required=False)


    price = forms.DecimalField(
        label="Цена, TJS",
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        max_value=Decimal("1000000"),
    )
    quantity = forms.IntegerField(label="Количество", min_value = 0, max_value = 100000)


    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        return name[:1].upper() + name[1:]

    def clean_active_substance(self):
        return " ".join(self.cleaned_data["active_substance"].split()).lower()

    def clean_dosage(self):
        return " ".join(self.cleaned_data["dosage"].split())

    def clean_manufacturer(self):
        return " ".join(self.cleaned_data["manufacturer"].split())

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and image.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Фото не должно быть больше 2 МБ")
        return image
