"""Модели данных игры."""
from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    """Абстрактная базовая модель: даты создания и изменения для всех моделей."""

    created_at = models.DateTimeField("создано", auto_now_add=True)
    updated_at = models.DateTimeField("изменено", auto_now=True)

    class Meta:
        abstract = True


DIFFICULTY_CHOICES = [
    ("easy", "Лёгкий"),
    ("normal", "Нормальный"),
    ("hard", "Сложный"),
]


class UserProfile(TimeStampedModel):
    """Дополнительные данные пользователя (создаётся автоматически, см. signals.py)."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    avatar = models.ImageField("аватар", upload_to="avatars/", blank=True, null=True)
    bio = models.TextField("о себе", blank=True, max_length=500)
    date_of_birth = models.DateField("дата рождения", blank=True, null=True)

    class Meta:
        verbose_name = "профиль"
        verbose_name_plural = "профили"

    def __str__(self):
        return f"Профиль {self.user.username}"


class GameSession(TimeStampedModel):
    """Одно сохранение игры. Последнее по дате = текущий прогресс."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions")
    game_state = models.JSONField("состояние игры", default=dict, blank=True)
    score = models.PositiveIntegerField("очки", default=0)
    level = models.PositiveIntegerField("уровень", default=1)
    difficulty = models.CharField("сложность", max_length=10, choices=DIFFICULTY_CHOICES, default="normal")
    time_played = models.PositiveIntegerField("время в игре, сек", default=0)
    is_completed = models.BooleanField("пройдена", default=False)

    class Meta:
        verbose_name = "игровая сессия"
        verbose_name_plural = "игровые сессии"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username}: {self.score} очков, ур. {self.level}"


class Leaderboard(TimeStampedModel):
    """Лучший результат игрока на каждом уровне сложности."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="leaderboard")
    difficulty = models.CharField("сложность", max_length=10, choices=DIFFICULTY_CHOICES, default="normal")
    score = models.PositiveIntegerField("очки", default=0)
    rank = models.PositiveIntegerField("место", default=0)
    date_achieved = models.DateTimeField("дата рекорда")

    class Meta:
        verbose_name = "запись таблицы лидеров"
        verbose_name_plural = "таблица лидеров"
        ordering = ["difficulty", "rank"]
        constraints = [models.UniqueConstraint(fields=["user", "difficulty"], name="one_record_per_difficulty")]

    def __str__(self):
        return f"#{self.rank} {self.user.username} ({self.score})"


class Achievement(TimeStampedModel):
    """Справочник достижений. required_score — выдаётся автоматически при наборе очков."""

    code = models.SlugField("код", unique=True)
    name = models.CharField("название", max_length=100)
    description = models.TextField("описание", blank=True)
    required_score = models.PositiveIntegerField(
        "нужно очков", null=True, blank=True, help_text="Пусто — выдаётся только вручную администратором"
    )

    class Meta:
        verbose_name = "достижение"
        verbose_name_plural = "достижения"

    def __str__(self):
        return self.name


class UserAchievement(TimeStampedModel):
    """Полученное пользователем достижение (связь многие-ко-многим)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="achievements")
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE, related_name="owners")

    class Meta:
        verbose_name = "достижение пользователя"
        verbose_name_plural = "достижения пользователей"
        constraints = [models.UniqueConstraint(fields=["user", "achievement"], name="unique_user_achievement")]

    def __str__(self):
        return f"{self.user.username} — {self.achievement.name}"


class DailyQuest(TimeStampedModel):
    """Ежедневное задание (доп. функционал). Генерируется автоматически раз в день."""

    date = models.DateField("дата", unique=True)
    title = models.CharField("задание", max_length=200)
    target_score = models.PositiveIntegerField("нужно очков за день")

    class Meta:
        verbose_name = "ежедневное задание"
        verbose_name_plural = "ежедневные задания"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.date}: {self.title}"
