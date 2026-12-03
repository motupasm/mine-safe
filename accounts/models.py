from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    class Role(models.TextChoices):
        OPERATOR = "operator"
        SUPERVISOR = "supervisor"
        SAFETY_OFFICER = "safety_officer"
        ADMIN = "admin"
    role = models.CharField(max_length=20 , choices=Role.choices , default=Role.OPERATOR)