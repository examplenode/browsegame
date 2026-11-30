"""5. Полный цикл основной услуги: «Игрок регистрируется, играет и сохраняет прогресс».

Проверяем ответы API, данные в БД и изменение количества объектов до/после каждого шага.
"""
from django.test import TestCase

from game.models import DailyQuest, GameSession, Leaderboard, UserAchievement

from .helpers import PASSWORD, client_for


class FullGameCycleTests(TestCase):
    def test_full_cycle(self):
        client = client_for()

        # 1. Регистрация
        resp = client.post("/api/auth/register/", {"username": "ivan", "password": PASSWORD}, format="json")
        self.assertEqual(resp.status_code, 201)

        # 2. Вход и обновление токена
        tokens = client.post("/api/auth/login/", {"username": "ivan", "password": PASSWORD}, format="json").data
        access = client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").data["access"]
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        # 3. Первое сохранение: появляются сессия, рекорд и два достижения
        counts_before = (GameSession.objects.count(), Leaderboard.objects.count(), UserAchievement.objects.count())
        self.assertEqual(counts_before, (0, 0, 0))
        state = {"hp": 50, "position": [3, 7], "items": ["sword"]}
        resp = client.post(
            "/api/game/save/",
            {"score": 1200, "level": 3, "difficulty": "hard", "time_played": 600, "game_state": state},
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual({a["code"] for a in resp.data["new_achievements"]}, {"first_save", "score_1000"})
        self.assertEqual(GameSession.objects.count(), 1)
        self.assertEqual(Leaderboard.objects.count(), 1)
        self.assertEqual(UserAchievement.objects.count(), 2)

        # данные в БД совпадают с отправленными
        session = GameSession.objects.get()
        self.assertEqual(
            (session.user.username, session.score, session.level, session.difficulty, session.game_state),
            ("ivan", 1200, 3, "hard", state),
        )

        # 4. Загрузка последнего сохранения
        self.assertEqual(client.get("/api/game/load/").data["game_state"], state)

        # 5. Игрок в рейтинге на 1 месте
        board = client.get("/api/leaderboard/?difficulty=hard").data
        self.assertEqual((board[0]["username"], board[0]["rank"], board[0]["score"]), ("ivan", 1, 1200))

        # 6. Ежедневное задание создаётся и учитывает очки
        self.assertEqual(DailyQuest.objects.count(), 0)
        quest = client.get("/api/daily-quest/").data
        self.assertEqual(DailyQuest.objects.count(), 1)
        self.assertEqual(quest["progress"], 1200)

        # 7. Хуже результат: сессия добавилась, рекорд не изменился, новых достижений нет
        resp = client.post("/api/game/save/", {"score": 300, "difficulty": "hard"}, format="json")
        self.assertEqual(resp.data["new_achievements"], [])
        self.assertEqual(GameSession.objects.count(), 2)
        self.assertEqual(Leaderboard.objects.get().score, 1200)
        self.assertEqual(client.get("/api/game/load/").data["score"], 300)  # загружается последнее

        # 8. Лучше результат: рекорд обновился, получено достижение «Мастер»
        resp = client.post("/api/game/save/", {"score": 6000, "difficulty": "hard"}, format="json")
        self.assertEqual([a["code"] for a in resp.data["new_achievements"]], ["score_5000"])
        self.assertEqual(Leaderboard.objects.get().score, 6000)
        self.assertEqual(len(client.get("/api/achievements/").data), 3)

    def test_ranks_between_players(self):
        for name, score in [("ivan", 100), ("masha", 500), ("petya", 300)]:
            client = client_for()
            client.post("/api/auth/register/", {"username": name, "password": PASSWORD}, format="json")
            token = client.post("/api/auth/login/", {"username": name, "password": PASSWORD}, format="json").data
            client.credentials(HTTP_AUTHORIZATION=f"Bearer {token['access']}")
            client.post("/api/game/save/", {"score": score}, format="json")

        ranks = {e.user.username: e.rank for e in Leaderboard.objects.select_related("user")}
        self.assertEqual(ranks, {"masha": 1, "petya": 2, "ivan": 3})
