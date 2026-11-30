"""1. Модели: создание, связи, автозаполнение дат, валидация."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from game.models import (
    Achievement,
    DailyQuest,
    GameSession,
    Leaderboard,
    TimeStampedModel,
    UserAchievement,
    UserProfile,
)

from .helpers import make_user


class ModelCreateTests(TestCase):
    """Каждую модель можно создать и она сохраняется в БД."""

    def setUp(self):
        self.user = make_user()

    def test_profile_created_automatically(self):
        # Профиль создаётся сигналом при создании пользователя
        self.assertEqual(UserProfile.objects.count(), 1)
        profile = self.user.profile
        profile.bio = "Люблю игры"
        profile.date_of_birth = "2004-05-01"
        profile.save()
        profile.refresh_from_db()
        self.assertEqual(profile.bio, "Люблю игры")
        self.assertEqual(str(profile.date_of_birth), "2004-05-01")

    def test_game_session_saved(self):
        session = GameSession.objects.create(
            user=self.user, score=150, level=2, difficulty="hard", time_played=60,
            is_completed=True, game_state={"hp": 10, "items": ["key"]},
        )
        saved = GameSession.objects.get(pk=session.pk)
        self.assertEqual(saved.score, 150)
        self.assertEqual(saved.game_state, {"hp": 10, "items": ["key"]})  # JSON читается обратно как dict
        self.assertTrue(saved.is_completed)

    def test_leaderboard_achievement_quest_saved(self):
        Leaderboard.objects.create(user=self.user, score=10, rank=1, date_achieved=timezone.now())
        achievement = Achievement.objects.create(code="test", name="Тест", required_score=10)
        UserAchievement.objects.create(user=self.user, achievement=achievement)
        DailyQuest.objects.create(date=timezone.localdate(), title="Набери 500", target_score=500)
        self.assertEqual(Leaderboard.objects.count(), 1)
        self.assertEqual(UserAchievement.objects.count(), 1)
        self.assertEqual(DailyQuest.objects.count(), 1)

    def test_default_achievements_from_migration(self):
        # Миграция 0002 добавляет стартовые достижения
        self.assertEqual(
            set(Achievement.objects.values_list("code", flat=True)), {"first_save", "score_1000", "score_5000"}
        )

    def test_str_methods(self):
        session = GameSession.objects.create(user=self.user, score=5)
        self.assertIn("player", str(session))
        self.assertIn("player", str(self.user.profile))


class RelationTests(TestCase):
    """Связи ForeignKey, OneToOne и многие-ко-многим (через UserAchievement)."""

    def setUp(self):
        self.user = make_user()
        self.other = make_user("other")

    def test_foreign_key_sessions(self):
        GameSession.objects.create(user=self.user, score=1)
        GameSession.objects.create(user=self.user, score=2)
        GameSession.objects.create(user=self.other, score=3)
        self.assertEqual(self.user.sessions.count(), 2)  # related_name="sessions"
        self.assertEqual(self.other.sessions.get().score, 3)

    def test_one_to_one_profile(self):
        self.assertEqual(self.user.profile.user, self.user)

    def test_many_to_many_achievements(self):
        first = Achievement.objects.get(code="first_save")
        master = Achievement.objects.get(code="score_5000")
        UserAchievement.objects.create(user=self.user, achievement=first)
        UserAchievement.objects.create(user=self.user, achievement=master)
        UserAchievement.objects.create(user=self.other, achievement=first)
        # с обеих сторон связи
        self.assertEqual(self.user.achievements.count(), 2)
        self.assertEqual(first.owners.count(), 2)
        self.assertEqual(set(first.owners.values_list("user__username", flat=True)), {"player", "other"})

    def test_cascade_delete_user(self):
        # При удалении пользователя удаляются все его данные (on_delete=CASCADE)
        GameSession.objects.create(user=self.user, score=1)
        Leaderboard.objects.create(user=self.user, score=1, date_achieved=timezone.now())
        UserAchievement.objects.create(user=self.user, achievement=Achievement.objects.first())
        self.user.delete()
        self.assertFalse(GameSession.objects.filter(user__username="player").exists())
        self.assertFalse(Leaderboard.objects.exists())
        self.assertFalse(UserAchievement.objects.exists())
        self.assertEqual(UserProfile.objects.count(), 1)  # остался только профиль other


class TimeStampTests(TestCase):
    """created_at и updated_at из абстрактной TimeStampedModel."""

    def test_abstract_model_has_no_table(self):
        self.assertTrue(TimeStampedModel._meta.abstract)

    def test_all_models_inherit_timestamps(self):
        for model in (UserProfile, GameSession, Leaderboard, Achievement, UserAchievement, DailyQuest):
            self.assertTrue(issubclass(model, TimeStampedModel), model.__name__)

    def test_dates_filled_on_create(self):
        before = timezone.now()
        session = GameSession.objects.create(user=make_user(), score=1)
        self.assertIsNotNone(session.created_at)
        self.assertIsNotNone(session.updated_at)
        self.assertGreaterEqual(session.created_at, before)

    def test_updated_at_changes_on_save_created_at_not(self):
        session = GameSession.objects.create(user=make_user(), score=1)
        # «Состариваем» запись на сутки напрямую в БД, чтобы разница была заметна
        yesterday = timezone.now() - timedelta(days=1)
        GameSession.objects.filter(pk=session.pk).update(created_at=yesterday, updated_at=yesterday)
        session.refresh_from_db()

        session.score = 2
        session.save()
        session.refresh_from_db()
        self.assertEqual(session.created_at, yesterday)  # дата создания не меняется
        self.assertGreater(session.updated_at, yesterday)  # дата изменения обновилась


class ValidationTests(TestCase):
    """Ограничения и уникальность на уровне моделей и БД."""

    def setUp(self):
        self.user = make_user()

    def test_one_leaderboard_record_per_difficulty(self):
        Leaderboard.objects.create(user=self.user, difficulty="hard", score=1, date_achieved=timezone.now())
        with self.assertRaises(IntegrityError), transaction.atomic():
            Leaderboard.objects.create(user=self.user, difficulty="hard", score=2, date_achieved=timezone.now())
        # на другой сложности можно
        Leaderboard.objects.create(user=self.user, difficulty="easy", score=2, date_achieved=timezone.now())

    def test_achievement_given_once(self):
        achievement = Achievement.objects.first()
        UserAchievement.objects.create(user=self.user, achievement=achievement)
        with self.assertRaises(IntegrityError), transaction.atomic():
            UserAchievement.objects.create(user=self.user, achievement=achievement)

    def test_unique_achievement_code_and_quest_date(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Achievement.objects.create(code="first_save", name="Дубль")
        DailyQuest.objects.create(date=timezone.localdate(), title="a", target_score=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            DailyQuest.objects.create(date=timezone.localdate(), title="b", target_score=2)

    def test_unique_username(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("player", password="x")

    def test_full_clean_errors(self):
        # full_clean() проверяет choices, длину, формат и минимальные значения
        session = GameSession(user=self.user, score=-1, difficulty="impossible")
        with self.assertRaises(ValidationError) as ctx:
            session.full_clean()
        self.assertIn("score", ctx.exception.message_dict)
        self.assertIn("difficulty", ctx.exception.message_dict)

        achievement = Achievement(code="плохой код!", name="x" * 101)
        with self.assertRaises(ValidationError) as ctx:
            achievement.full_clean()
        self.assertIn("code", ctx.exception.message_dict)
        self.assertIn("name", ctx.exception.message_dict)

    def test_valid_model_passes_full_clean(self):
        GameSession(user=self.user, score=10, difficulty="easy").full_clean()  # без исключения
