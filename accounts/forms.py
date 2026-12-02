from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User



class RegisterForm(UserCreationForm):

    class Meta(UserCreationForm.Meta):

        model = User
        fields = ('username', 'email')

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            self.add_error("email", "Этот email уже занят")
        return email


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("username", "first_name", "last_name")

        labels = {
            "username": "Имя пользователя",
            "first_name": "Имя",
            "last_name": "Фамилия",
        }