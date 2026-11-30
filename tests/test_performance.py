"""Производительность: нет проблемы N+1.

N+1 — когда на список из N строк делается N дополнительных запросов к БД.
Проверяем: число запросов не растёт, если записей стало больше.
"""
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from game.models import Achievement, GameSession, Leaderboard, UserAchievement

from .helpers import client_for, make_admin, make_user


class NPlusOneTests(TestCase):
    def count_queries(self, client, url):
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(client.get(url).status_code, 200)
        return len(ctx)

    def add_players(self, start, count):
        for i in range(start, start + count):
            user = make_user(f"player{i}")
            GameSession.objects.create(user=user, score=i)
            Leaderboard.objects.create(user=user, score=i, rank=i, date_achieved=timezone.now())

    def assert_constant(self, client, url):
        self.add_players(0, 2)
        few = self.count_queries(client, url)
        self.add_players(2, 20)
        many = self.count_queries(client, url)
        self.assertEqual(few, many, f"{url}: {few} запросов для 2 записей, {many} для 22")

    def test_leaderboard_api(self):
        self.assert_constant(client_for(), "/api/leaderboard/")

    def test_admin_sessions_list(self):
        self.assert_constant(client_for(make_admin()), "/admin/game/gamesession/")

    def test_admin_leaderboard_list(self):
        self.assert_constant(client_for(make_admin()), "/admin/game/leaderboard/")

    def test_admin_profiles_list(self):
        self.assert_constant(client_for(make_admin()), "/admin/game/userprofile/")

    def test_my_achievements_api(self):
        user = make_user()
        client = client_for(user)
        UserAchievement.objects.create(user=user, achievement=Achievement.objects.get(code="first_save"))
        few = self.count_queries(client, "/api/achievements/")
        for achievement in Achievement.objects.exclude(code="first_save"):
            UserAchievement.objects.create(user=user, achievement=achievement)
        self.assertEqual(few, self.count_queries(client, "/api/achievements/"))
