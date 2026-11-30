"""3. Представления: HTTP-статусы для разных пользователей, редиректы, CRUD."""
from django.test import TestCase

from game.models import Achievement, GameSession

from .helpers import PASSWORD, client_for, make_admin, make_user


class StatusCodeTests(TestCase):
    """Все адреса возвращают ожидаемый статус для гостя, игрока и администратора.

    Для API «нет доступа» — это 401 (стандарт REST: нужен токен), для админки — 302 (редирект на вход).
    """

    # адрес: (гость, игрок, админ)
    EXPECTED = {
        "/": (200, 200, 200),
        "/api/leaderboard/": (200, 200, 200),
        "/api/profiles/player/": (200, 200, 200),
        "/api/profiles/nobody/": (404, 404, 404),
        "/no-such-page/": (404, 404, 404),
        "/api/profile/": (401, 200, 200),
        "/api/game/load/": (401, 200, 200),
        "/api/achievements/": (401, 200, 200),
        "/api/daily-quest/": (401, 200, 200),
        "/admin/": (302, 302, 200),
        "/admin/game/gamesession/": (302, 302, 200),
        "/admin/auth/user/": (302, 302, 200),
    }

    def test_status_codes(self):
        player, admin = make_user("player"), make_admin()
        for user in (player, admin):
            GameSession.objects.create(user=user, score=1)  # чтобы было что загрузить
        clients = {"гость": client_for(), "игрок": client_for(player), "админ": client_for(admin)}
        for url, codes in self.EXPECTED.items():
            for (role, client), code in zip(clients.items(), codes):
                with self.subTest(url=url, role=role):
                    self.assertEqual(client.get(url).status_code, code)

    def test_custom_404_page(self):
        # Вместо отладочной страницы Django показывается своя 404 с оформлением
        resp = client_for().get("/no-such-page/")
        self.assertEqual(resp.status_code, 404)
        self.assertTemplateUsed(resp, "404.html")
        self.assertContains(resp, "страница не найдена", status_code=404)


class RedirectTests(TestCase):
    def test_guest_redirected_to_admin_login(self):
        resp = client_for().get("/admin/")
        self.assertRedirects(resp, "/admin/login/?next=/admin/")

    def test_admin_login_redirects_to_panel(self):
        make_admin()
        resp = client_for().post(
            "/admin/login/?next=/admin/", {"username": "admin", "password": PASSWORD, "next": "/admin/"}
        )
        self.assertRedirects(resp, "/admin/")

    def test_failed_login_stays_on_page(self):
        make_user("ivan")
        resp = client_for().post("/admin/login/", {"username": "ivan", "password": PASSWORD})
        self.assertEqual(resp.status_code, 200)  # редиректа нет, форма показана снова с ошибкой
        self.assertTrue(resp.context["form"].errors)

    def test_create_object_redirects_to_list(self):
        resp = client_for(make_admin()).post(
            "/admin/game/achievement/add/", {"name": "Новичок", "code": "novice", "required_score": "10"}
        )
        self.assertRedirects(resp, "/admin/game/achievement/")


class AdminCrudTests(TestCase):
    """CRUD через представления админки на примере достижений."""

    def setUp(self):
        self.client = client_for(make_admin())

    def test_create_read_update_delete(self):
        count = Achievement.objects.count()

        # Create
        self.client.post("/admin/game/achievement/add/", {"name": "Новичок", "code": "novice", "required_score": "10"})
        self.assertEqual(Achievement.objects.count(), count + 1)
        achievement = Achievement.objects.get(code="novice")

        # Read: список и карточка
        self.assertContains(self.client.get("/admin/game/achievement/"), "Новичок")
        self.assertEqual(self.client.get(f"/admin/game/achievement/{achievement.pk}/change/").status_code, 200)

        # Update
        self.client.post(
            f"/admin/game/achievement/{achievement.pk}/change/",
            {"name": "Опытный", "code": "novice", "required_score": "20"},
        )
        achievement.refresh_from_db()
        self.assertEqual((achievement.name, achievement.required_score), ("Опытный", 20))

        # Delete
        resp = self.client.post(f"/admin/game/achievement/{achievement.pk}/delete/", {"post": "yes"})
        self.assertRedirects(resp, "/admin/game/achievement/")
        self.assertEqual(Achievement.objects.count(), count)


class ApiCrudTests(TestCase):
    """CRUD через API игрока. Удаления в API нет намеренно: игрок не стирает историю,
    удаляет администратор (проверено в AdminCrudTests)."""

    def setUp(self):
        self.client = client_for(make_user())

    def test_create_and_read_save(self):
        resp = self.client.post("/api/game/save/", {"score": 50, "level": 2, "game_state": {"x": 1}}, format="json")
        self.assertEqual(resp.status_code, 201)
        loaded = self.client.get("/api/game/load/").data
        self.assertEqual((loaded["score"], loaded["game_state"]), (50, {"x": 1}))

    def test_update_profile(self):
        resp = self.client.patch("/api/profile/", {"bio": "Привет", "email": "p@mail.ru"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.get("/api/profile/").data["bio"], "Привет")

    def test_load_without_saves(self):
        self.assertEqual(self.client.get("/api/game/load/").status_code, 404)
