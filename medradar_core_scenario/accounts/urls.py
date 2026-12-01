from django.urls import path
from .views import *

urlpatterns = [
    path('', home_page, name = 'home'),
    path('search/', home_page, name='search'),
    path('register/', registration, name='register'),
    path('verify/<int:id>/', verify_email, name='verify_email'),
    path('verify/<int:id>/resend/', resend_code, name='resend_code'),
    path('choose-role/', choose_role, name='choose_role'),
    path('login/', login_user, name='login'),
    path('logout/', logout_user, name='logout'),
]
