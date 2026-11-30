"""Общие функции для тестов (файл не начинается с test, поэтому сам тестами не считается)."""
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

PASSWORD = "Str0ngPass!42"


def make_user(username="player", **extra):
    """Обычный игрок. create_user хеширует пароль, профиль создаётся сигналом."""
    return User.objects.create_user(username=username, password=PASSWORD, **extra)


def make_admin(username="admin"):
    return User.objects.create_superuser(username=username, email="admin@example.com", password=PASSWORD)


def client_for(user=None):
    """Клиент от имени пользователя: JWT-токен для API + сессия для админки.
    Без пользователя — гость."""
    client = APIClient()
    if user is not None:
        token = RefreshToken.for_user(user).access_token
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        client.force_login(user)
    return client
