"""6. Дополнительный функционал: фильтрация рейтинга и ежедневные задания."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from game.models import Achievement, DailyQuest, GameSession, Leaderboard
from game.services import QUEST_TARGETS

from .helpers import client_for, make_user


class LeaderboardFilterTests(TestCase):
    def setUp(self):
        now = timezone.now()
        self.records = {
            "ivan": Leaderboard.objects.create(user=make_user("ivan"), difficulty="easy", score=100, rank=1,
                                               date_achieved=now - timedelta(days=10)),
            "masha": Leaderboard.objects.create(user=make_user("masha"), difficulty="hard", score=500, rank=1,
                                                date_achieved=now),
            "petya": Leaderboard.objects.create(user=make_user("petya"), difficulty="hard", score=300, rank=2,
                                                date_achieved=now - timedelta(days=3)),
        }
        self.client = client_for()

    def names(self, query=""):
        return [row["username"] for row in self.client.get(f"/api/leaderboard/{query}").data]

    def test_no_filter_returns_all(self):
        self.assertEqual(sorted(self.names()), ["ivan", "masha", "petya"])

    def test_filter_by_difficulty(self):
        self.assertEqual(self.names("?difficulty=hard"), ["masha", "petya"])  # отсортированы по месту
        self.assertEqual(self.names("?difficulty=easy"), ["ivan"])
        self.assertEqual(self.names("?difficulty=normal"), [])

    def test_filter_by_date(self):
        week_ago = (timezone.localdate() - timedelta(days=7)).isoformat()
        two_days_ago = (timezone.localdate() - timedelta(days=2)).isoformat()
        self.assertEqual(sorted(self.names(f"?date_from={week_ago}")), ["masha", "petya"])
        self.assertEqual(sorted(self.names(f"?date_to={two_days_ago}")), ["ivan", "petya"])
        self.assertEqual(self.names(f"?date_from={week_ago}&date_to={two_days_ago}"), ["petya"])

    def test_combined_filters(self):
        today = timezone.localdate().isoformat()
        self.assertEqual(self.names(f"?difficulty=hard&date_from={today}"), ["masha"])

    def test_bad_date_ignored(self):
        self.assertEqual(len(self.names("?date_from=вчера")), 3)  # неверная дата не ломает запрос


class DailyQuestTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client = client_for(self.user)

    def test_one_quest_per_day(self):
        first = self.client.get("/api/daily-quest/").data
        second = self.client.get("/api/daily-quest/").data
        self.assertEqual(first, second)
        self.assertEqual(DailyQuest.objects.count(), 1)
        self.assertIn(first["target_score"], QUEST_TARGETS)
        self.assertEqual(first["date"], timezone.localdate().isoformat())

    def test_progress_counts_only_today(self):
        old = GameSession.objects.create(user=self.user, score=10000)
        GameSession.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=1))
        GameSession.objects.create(user=self.user, score=200)
        GameSession.objects.create(user=self.user, score=300)
        quest = self.client.get("/api/daily-quest/").data
        self.assertEqual(quest["progress"], 500)  # вчерашние 10000 не считаются

    def test_quest_done(self):
        DailyQuest.objects.create(date=timezone.localdate(), title="Набери 500 очков за день", target_score=500)
        self.assertFalse(self.client.get("/api/daily-quest/").data["is_done"])
        GameSession.objects.create(user=self.user, score=500)
        self.assertTrue(self.client.get("/api/daily-quest/").data["is_done"])

    def test_other_players_not_counted(self):
        GameSession.objects.create(user=make_user("other"), score=5000)
        self.assertEqual(self.client.get("/api/daily-quest/").data["progress"], 0)


class AchievementRulesTests(TestCase):
    def test_manual_only_achievement_not_given_automatically(self):
        Achievement.objects.create(code="moderator_pick", name="Выбор модератора")  # без required_score
        resp = client_for(make_user()).post("/api/game/save/", {"score": 999999}, format="json")
        self.assertNotIn("moderator_pick", [a["code"] for a in resp.data["new_achievements"]])
