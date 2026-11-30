"""2. Формы.

Приложение — это API, поэтому HTML-форм у игрока нет: их роль играют сериализаторы DRF
(они так же проверяют данные и возвращают ошибки по полям). Форма входа в админку —
обычная Django-форма AdminAuthenticationForm, её тоже проверяем.
"""
from django.contrib.admin.forms import AdminAuthenticationForm
from django.test import TestCase
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from game.serializers import GameSessionSerializer, ProfileSerializer, RegisterSerializer

from .helpers import PASSWORD, client_for, make_admin, make_user


class RegisterFormTests(TestCase):
    def test_valid_data(self):
        form = RegisterSerializer(data={"username": "ivan", "email": "ivan@mail.ru", "password": PASSWORD})
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertEqual(user.username, "ivan")

    def test_weak_password(self):
        form = RegisterSerializer(data={"username": "ivan", "password": "123"})
        self.assertFalse(form.is_valid())
        self.assertIn("password", form.errors)  # слишком короткий / слишком простой / только цифры

    def test_duplicate_username(self):
        make_user("ivan")
        form = RegisterSerializer(data={"username": "ivan", "password": PASSWORD})
        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)

    def test_missing_and_bad_fields(self):
        form = RegisterSerializer(data={"email": "не-почта"})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"username", "password", "email"})

    def test_errors_returned_by_api(self):
        resp = client_for().post("/api/auth/register/", {"username": "", "password": "1"}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("username", resp.data)
        self.assertIn("password", resp.data)


class LoginFormTests(TestCase):
    def setUp(self):
        make_user("ivan")

    def test_valid_login_gives_tokens(self):
        form = TokenObtainPairSerializer(data={"username": "ivan", "password": PASSWORD})
        self.assertTrue(form.is_valid())
        self.assertIn("access", form.validated_data)
        self.assertIn("refresh", form.validated_data)

    def test_wrong_password(self):
        form = TokenObtainPairSerializer(data={"username": "ivan", "password": "wrong"})
        with self.assertRaises(AuthenticationFailed):
            form.is_valid()

    def test_missing_password(self):
        form = TokenObtainPairSerializer(data={"username": "ivan"})
        self.assertFalse(form.is_valid())
        self.assertIn("password", form.errors)

    def test_wrong_password_via_api(self):
        resp = client_for().post("/api/auth/login/", {"username": "ivan", "password": "wrong"}, format="json")
        self.assertEqual(resp.status_code, 401)
        self.assertIn("detail", resp.data)


class AdminLoginFormTests(TestCase):
    def test_admin_valid(self):
        make_admin()
        form = AdminAuthenticationForm(data={"username": "admin", "password": PASSWORD})
        self.assertTrue(form.is_valid())

    def test_regular_user_rejected(self):
        # Обычный игрок не может войти в админку: форма выдаёт ошибку
        make_user("ivan")
        form = AdminAuthenticationForm(data={"username": "ivan", "password": PASSWORD})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.non_field_errors())

    def test_wrong_password(self):
        make_admin()
        form = AdminAuthenticationForm(data={"username": "admin", "password": "wrong"})
        self.assertFalse(form.is_valid())


class GameAndProfileFormTests(TestCase):
    def test_save_form_valid(self):
        form = GameSessionSerializer(data={"score": 10, "level": 2, "difficulty": "easy", "game_state": {"a": 1}})
        self.assertTrue(form.is_valid(), form.errors)

    def test_save_form_invalid(self):
        form = GameSessionSerializer(data={"score": -5, "level": "десять", "difficulty": "zzz"})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"score", "level", "difficulty"})

    def test_profile_form_invalid_date(self):
        form = ProfileSerializer(data={"date_of_birth": "31-31-2000", "email": "bad"}, partial=True)
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"date_of_birth", "email"})
