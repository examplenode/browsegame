"""Тесты основных сценариев API. Запуск: python manage.py test"""
from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from .models import Achievement, Leaderboard


class GameApiTests(APITestCase):
    def register_and_login(self, username="player1"):
        resp = self.client.post(
            "/api/auth/register/", {"username": username, "password": "Str0ngPass!42"}, format="json"
        )
        self.assertEqual(resp.status_code, 201)
        tokens = self.client.post(
            "/api/auth/login/", {"username": username, "password": "Str0ngPass!42"}, format="json"
        ).data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        return tokens

    def test_password_is_hashed(self):
        self.register_and_login()
        self.assertTrue(User.objects.get(username="player1").password.startswith("pbkdf2_"))

    def test_guest_permissions(self):
        # гость видит лидеров, но не может сохранять игру
        self.assertEqual(self.client.get("/api/leaderboard/").status_code, 200)
        self.assertEqual(self.client.post("/api/game/save/", {}, format="json").status_code, 401)
        self.assertEqual(self.client.get("/api/profile/").status_code, 401)

    def test_refresh_token(self):
        tokens = self.register_and_login()
        resp = self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertIn("access", resp.data)

    def test_save_load_leaderboard_achievements(self):
        self.register_and_login()
        save = self.client.post(
            "/api/game/save/",
            {"score": 1200, "level": 3, "difficulty": "hard", "game_state": {"hp": 50, "items": ["sword"]}},
            format="json",
        )
        self.assertEqual(save.status_code, 201)
        # достижение «1000 очков» выдано автоматически (создаётся миграцией 0002)
        self.assertIn("score_1000", [a["code"] for a in save.data["new_achievements"]])

        load = self.client.get("/api/game/load/")
        self.assertEqual(load.data["game_state"], {"hp": 50, "items": ["sword"]})

        board = self.client.get("/api/leaderboard/?difficulty=hard").data
        self.assertEqual(board[0]["username"], "player1")
        self.assertEqual(board[0]["rank"], 1)
        self.assertEqual(self.client.get("/api/leaderboard/?difficulty=easy").data, [])

        achievements = self.client.get("/api/achievements/").data
        self.assertTrue(any(a["achievement"]["code"] == "score_1000" for a in achievements))

        quest = self.client.get("/api/daily-quest/").data
        self.assertEqual(quest["progress"], 1200)

    def test_ranks_and_public_profile(self):
        self.register_and_login("alice")
        self.client.post("/api/game/save/", {"score": 100}, format="json")
        self.register_and_login("bob")
        self.client.post("/api/game/save/", {"score": 500}, format="json")
        self.assertEqual(Leaderboard.objects.get(user__username="bob").rank, 1)
        self.assertEqual(Leaderboard.objects.get(user__username="alice").rank, 2)

        self.client.credentials()  # снова гость
        profile = self.client.get("/api/profiles/alice/")
        self.assertEqual(profile.status_code, 200)
        self.assertNotIn("date_of_birth", profile.data)

    def test_update_profile(self):
        self.register_and_login()
        resp = self.client.patch("/api/profile/", {"bio": "Люблю игры", "date_of_birth": "2004-05-01"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["bio"], "Люблю игры")

    def test_admin_xlsx_export(self):
        self.register_and_login()
        self.client.post("/api/game/save/", {"score": 10}, format="json")
        admin = User.objects.create_superuser("admin", "a@a.ru", "Adm1nPass!42")
        self.client.force_login(admin)
        from .models import GameSession

        ids = [str(s.pk) for s in GameSession.objects.all()]
        url = "/admin/game/gamesession/"
        page = self.client.post(url, {"action": "export_xlsx", "_selected_action": ids})
        self.assertContains(page, "Скачать XLSX")
        resp = self.client.post(
            url, {"action": "export_xlsx", "_selected_action": ids, "apply": "1", "fields": ["username", "score"]}
        )
        self.assertEqual(resp["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    def test_admin_add_user(self):
        # создание пользователя через админку не должно ломаться из-за автосоздания профиля
        admin = User.objects.create_superuser("admin", "a@a.ru", "Adm1nPass!42")
        self.client.force_login(admin)
        self.client.post(
            "/admin/auth/user/add/",
            {"username": "newbie", "password1": "Str0ngPass!42", "password2": "Str0ngPass!42", "usable_password": "true"},
        )
        self.assertTrue(User.objects.get(username="newbie").profile)

    def test_manual_only_achievement_not_auto(self):
        Achievement.objects.create(code="moderator_pick", name="Выбор модератора")
        self.register_and_login()
        save = self.client.post("/api/game/save/", {"score": 999999}, format="json")
        self.assertNotIn("moderator_pick", [a["code"] for a in save.data["new_achievements"]])
