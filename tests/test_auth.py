"""4. Аутентификация и авторизация: гость, игрок, администратор."""
from django.test import TestCase

from game.models import GameSession

from .helpers import PASSWORD, client_for, make_admin, make_user

CLOSED_API = ["/api/profile/", "/api/game/load/", "/api/achievements/", "/api/daily-quest/"]
ADMIN_PAGES = [
    "/admin/",
    "/admin/auth/user/",
    "/admin/game/userprofile/",
    "/admin/game/gamesession/",
    "/admin/game/leaderboard/",
    "/admin/game/achievement/",
    "/admin/game/userachievement/",
    "/admin/game/dailyquest/",
]


class GuestTests(TestCase):
    def setUp(self):
        self.client = client_for()

    def test_no_access_to_closed_api(self):
        for url in CLOSED_API:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.post("/api/game/save/", {"score": 1}, format="json").status_code, 401)
        self.assertEqual(GameSession.objects.count(), 0)

    def test_no_access_to_admin(self):
        for url in ADMIN_PAGES:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 302)

    def test_can_view_leaderboard_and_public_profile(self):
        make_user("ivan")
        self.assertEqual(self.client.get("/api/leaderboard/").status_code, 200)
        self.assertEqual(self.client.get("/api/profiles/ivan/").status_code, 200)

    def test_bad_token_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer fake.token.value")
        self.assertEqual(self.client.get("/api/profile/").status_code, 401)


class PlayerTests(TestCase):
    def setUp(self):
        self.ivan, self.masha = make_user("ivan"), make_user("masha")
        self.ivan_client, self.masha_client = client_for(self.ivan), client_for(self.masha)

    def test_access_to_own_functions(self):
        for url in CLOSED_API[:1] + CLOSED_API[2:]:
            with self.subTest(url=url):
                self.assertEqual(self.ivan_client.get(url).status_code, 200)

    def test_no_access_to_admin(self):
        for url in ADMIN_PAGES:
            with self.subTest(url=url):
                self.assertEqual(self.ivan_client.get(url).status_code, 302)

    def test_sees_only_own_save(self):
        self.ivan_client.post("/api/game/save/", {"score": 999, "game_state": {"secret": 1}}, format="json")
        self.assertEqual(self.masha_client.get("/api/game/load/").status_code, 404)  # чужое не видно
        self.assertEqual(self.ivan_client.get("/api/game/load/").data["score"], 999)

    def test_edits_only_own_profile(self):
        self.masha_client.patch("/api/profile/", {"bio": "Маша"}, format="json")
        self.ivan.profile.refresh_from_db()
        self.masha.profile.refresh_from_db()
        self.assertEqual(self.masha.profile.bio, "Маша")
        self.assertEqual(self.ivan.profile.bio, "")

    def test_public_profile_hides_private_data(self):
        data = self.masha_client.get("/api/profiles/ivan/").data
        self.assertNotIn("email", data)
        self.assertNotIn("date_of_birth", data)

    def test_blocked_user_cannot_login(self):
        self.ivan.is_active = False
        self.ivan.save()
        resp = client_for().post("/api/auth/login/", {"username": "ivan", "password": PASSWORD}, format="json")
        self.assertEqual(resp.status_code, 401)


class AdminTests(TestCase):
    def setUp(self):
        self.client = client_for(make_admin())

    def test_access_to_all_admin_pages(self):
        for url in ADMIN_PAGES:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_sees_all_players_data(self):
        for name in ("ivan", "masha"):
            GameSession.objects.create(user=make_user(name), score=1)
        page = self.client.get("/admin/game/gamesession/")
        self.assertContains(page, "ivan")
        self.assertContains(page, "masha")

    def test_can_open_password_reset(self):
        user = make_user("ivan")
        self.assertEqual(self.client.get(f"/admin/auth/user/{user.pk}/password/").status_code, 200)
