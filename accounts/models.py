from django.db import models
from django.contrib.auth.models import AbstractUser
from django.db.models.functions import Lower

class User(AbstractUser):
    email = models.EmailField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name = 'unique_user_email_case_intensive'
            )
        ]

    def __str__(self):
        return self.username


class EmailConfirm(models.Model):
    user = models.OneToOneField(User, on_delete = models.CASCADE)
    code = models.CharField(max_length = 6)
    created_at = models.DateTimeField(auto_now_add = True)
    updated_at = models.DateTimeField(auto_now=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f'{self.user.username} - {self.code}'