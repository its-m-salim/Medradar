import secrets
import smtplib
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.models import Group
from django.core.mail import BadHeaderError, send_mail
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ProfileForm, RegisterForm
from .models import EmailConfirm, User


def is_pharmacist(user):
    return user.groups.filter(name="pharmacist").exists()


def is_customer(user):
    return user.groups.filter(name="customer").exists()


def get_home_url(user):
    if user.is_superuser:
        return reverse("admin:index")

    if user.groups.filter(name="manager").exists():
        return reverse("panel:dashboard")

    if is_pharmacist(user):
        return reverse("pharmacies:pharmacy_home")

    if is_customer(user):
        return reverse("search")

    return reverse("choose_role")


def home_page(request):
    return redirect("search")


def send_code(user):
    code = f"{secrets.randbelow(1000000):06d}"
    EmailConfirm.objects.update_or_create(
        user=user,
        defaults={"code": code, "attempts": 0},
    )

    try:
        send_mail(
            "Код подтверждения MedRadar",
            f"Ваш код подтверждения: {code}",
            None,
            [user.email],
        )
    except (BadHeaderError, smtplib.SMTPException, OSError):
        return False

    return True


def registration(request):
    if request.user.is_authenticated:
        return redirect(get_home_url(request.user))

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.is_active = False
                    user.save()
            except IntegrityError:
                form.add_error("email", "Этот email уже занят")
            else:
                if send_code(user):
                    messages.info(request, "Вам отправлен 6-значный код")
                else:
                    messages.error(
                        request,
                        "Не удалось отправить письмо. Попробуйте запросить код ещё раз",
                    )
                return redirect("verify_email", id=user.id)
    else:
        form = RegisterForm()

    return render(request, "accounts/register.html", {"form": form})


def verify_email(request, id):
    user = get_object_or_404(User, pk=id, is_active=False)

    if request.method == "POST":
        record = EmailConfirm.objects.filter(user=user).first()
        code = request.POST.get("code", "").strip()

        if record is None:
            messages.error(request, "Запросите новый код подтверждения")
            return redirect("verify_email", id=user.id)

        if record.updated_at < timezone.now() - timedelta(minutes=10):
            messages.error(request, "Срок действия кода истёк. Запросите новый")
            return redirect("verify_email", id=user.id)

        if record.attempts >= 5:
            messages.error(request, "Число попыток исчерпано. Запросите новый код")
            return redirect("verify_email", id=user.id)

        if not secrets.compare_digest(record.code, code):
            record.attempts += 1
            record.save(update_fields=("attempts",))
            messages.error(request, "Неверный код")
            return redirect("verify_email", id=user.id)

        user.is_active = True
        user.save(update_fields=("is_active",))
        record.delete()
        login(request, user)
        return redirect("choose_role")

    return render(request, "accounts/verify_email.html", {"user_id": user.id})


@require_POST
def resend_code(request, id):
    user = get_object_or_404(User, pk=id, is_active=False)

    if send_code(user):
        messages.success(request, "Новый код отправлен на почту")
    else:
        messages.error(request, "Не удалось отправить письмо. Попробуйте позже")

    return redirect("verify_email", id=user.id)


def login_user(request):
    if request.user.is_authenticated:
        return redirect(get_home_url(request.user))

    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect(get_home_url(user))

        username = request.POST.get("username", "").strip()
        inactive_user = User.objects.filter(
            username__iexact=username,
            is_active=False,
        ).first()
        password = request.POST.get("password", "")

        if inactive_user is not None and inactive_user.check_password(password):
            if send_code(inactive_user):
                messages.info(request, "Подтвердите email: мы отправили новый код")
            else:
                messages.error(request, "Не удалось отправить письмо. Попробуйте позже")
            return redirect("verify_email", id=inactive_user.id)
    else:
        form = AuthenticationForm()

    return render(request, "accounts/login.html", {"form": form})


@login_required
def choose_role(request):
    if request.user.groups.filter(
        name__in=("customer", "pharmacist", "manager")
    ).exists():
        return redirect(get_home_url(request.user))

    if request.method == "POST":
        role = request.POST.get("role", "").strip()
        if role not in ("customer", "pharmacist"):
            messages.error(request, "Выберите доступную роль")
            return redirect("choose_role")

        group = Group.objects.filter(name=role).first()
        if group is None:
            messages.error(request, "Роли не настроены. Обратитесь к администратору")
            return redirect("choose_role")

        request.user.groups.add(group)
        if role == "pharmacist":
            return redirect("pharmacies:create_pharmacy")
        return redirect("search")

    return render(request, "choose_role.html")


@login_required
def profile(request):
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Профиль обновлён")
            return redirect("profile")
    else:
        form = ProfileForm(instance=request.user)

    return render(
        request,
        "accounts/profile.html",
        {"form": form, "profile_user": request.user},
    )


@login_required
def change_password(request):
    if request.method == "POST":
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Пароль изменён")
            return redirect("profile")
    else:
        form = PasswordChangeForm(request.user)

    return render(request, "accounts/change_password.html", {"form": form})


@login_required
@require_POST
def logout_user(request):
    logout(request)
    return redirect("login")
