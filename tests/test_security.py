"""8. Безопасность: попытки SQL-инъекций и XSS, хранение паролей."""
from urllib.parse import quote

from django.contrib.auth.models import User
from django.test import TestCase

from game.models import GameSession, Leaderboard

from .helpers import PASSWORD, client_for, make_admin, make_user

SQL_PAYLOADS = [
    "' OR '1'='1",
    "'; DROP TABLE auth_user; --",
    "hard' UNION SELECT username, password FROM auth_user --",
]
XSS = "<script>alert('xss')</script>"


class SqlInjectionTests(TestCase):
    """ORM передаёт значения параметрами, поэтому «SQL» в данных — просто текст."""

    def setUp(self):
        self.user = make_user("ivan")
        GameSession.objects.create(user=self.user, score=10)
        client_for(self.user).post("/api/game/save/", {"score": 100, "difficulty": "hard"}, format="json")
        self.client = client_for()

    def assert_db_intact(self):
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Leaderboard.objects.count(), 1)

    def test_leaderboard_filter(self):
        for payload in SQL_PAYLOADS:
            with self.subTest(payload=payload):
                resp = self.client.get("/api/leaderboard/", {"difficulty": payload, "date_from": payload})
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data, [])  # ничего не «утекло»
        self.assert_db_intact()

    def test_public_profile(self):
        for payload in SQL_PAYLOADS:
            with self.subTest(payload=payload):
                self.assertEqual(self.client.get(f"/api/profiles/{quote(payload)}/").status_code, 404)
        self.assert_db_intact()

    def test_login(self):
        for payload in SQL_PAYLOADS:
            with self.subTest(payload=payload):
                resp = self.client.post("/api/auth/login/", {"username": payload, "password": payload}, format="json")
                self.assertEqual(resp.status_code, 401)
        self.assert_db_intact()

    def test_register(self):
        for payload in SQL_PAYLOADS:
            with self.subTest(payload=payload):
                resp = self.client.post("/api/auth/register/", {"username": payload, "password": PASSWORD}, format="json")
                self.assertEqual(resp.status_code, 400)  # недопустимые символы в имени
        self.assert_db_intact()

    def test_admin_search(self):
        page = client_for(make_admin()).get("/admin/game/gamesession/", {"q": SQL_PAYLOADS[0]})
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "0 результатов")  # поиск ничего не нашёл, а не «выдал всё»


class XssTests(TestCase):
    def setUp(self):
        self.user = make_user("ivan")
        self.client = client_for(self.user)
        self.admin = client_for(make_admin())

    def test_script_in_bio_escaped_in_admin(self):
        self.client.patch("/api/profile/", {"bio": XSS}, format="json")
        page = self.admin.get("/admin/game/userprofile/").content.decode()
        self.assertNotIn(XSS, page)  # исполняемого тега нет
        self.assertIn("&lt;script&gt;", page)  # он превращён в безопасный текст

    def test_script_in_game_state_escaped_in_admin(self):
        self.client.post("/api/game/save/", {"score": 1, "game_state": {"name": XSS}}, format="json")
        session = GameSession.objects.get()
        page = self.admin.get(f"/admin/game/gamesession/{session.pk}/change/").content.decode()
        self.assertNotIn(XSS, page)

    def test_api_returns_json_not_html(self):
        self.client.patch("/api/profile/", {"bio": XSS}, format="json")
        resp = client_for().get("/api/profiles/ivan/", HTTP_ACCEPT="application/json")
        self.assertEqual(resp["Content-Type"], "application/json")  # браузер не выполнит скрипт из JSON
        self.assertEqual(resp.json()["bio"], XSS)  # данные не искажены

    def test_script_in_username_rejected(self):
        resp = client_for().post("/api/auth/register/", {"username": XSS, "password": PASSWORD}, format="json")
        self.assertEqual(resp.status_code, 400)


class PasswordTests(TestCase):
    def test_password_stored_as_hash(self):
        client_for().post("/api/auth/register/", {"username": "ivan", "password": PASSWORD}, format="json")
        user = User.objects.get(username="ivan")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertNotIn(PASSWORD, user.password)
        self.assertTrue(user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(user.check_password(PASSWORD))

    def test_password_not_returned_by_api(self):
        resp = client_for().post("/api/auth/register/", {"username": "ivan", "password": PASSWORD}, format="json")
        self.assertNotIn("password", resp.data)

    def test_same_password_different_hashes(self):
        # Соль: у одинаковых паролей разные хеши
        self.assertNotEqual(make_user("a").password, make_user("b").password)
