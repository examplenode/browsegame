"""Бизнес-логика: обновление рейтинга, выдача достижений, ежедневные задания.
Везде используется только ORM Django — это защищает от SQL-инъекций."""
import random

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import Achievement, DailyQuest, GameSession, Leaderboard, UserAchievement

# Шаблоны для генерации ежедневных заданий
QUEST_TARGETS = [500, 1000, 1500, 2000, 3000]


@transaction.atomic
def update_leaderboard(session: GameSession):
    """Сохраняем лучший результат игрока и пересчитываем места на этой сложности."""
    entry, created = Leaderboard.objects.get_or_create(
        user=session.user,
        difficulty=session.difficulty,
        defaults={"score": session.score, "date_achieved": timezone.now()},
    )
    if not created and session.score > entry.score:
        entry.score = session.score
        entry.date_achieved = timezone.now()
        entry.save()

    # Пересчёт мест: больше очков — выше место, при равенстве раньше набравший выше.
    entries = Leaderboard.objects.filter(difficulty=session.difficulty).order_by("-score", "date_achieved")
    for position, item in enumerate(entries, start=1):
        if item.rank != position:
            item.rank = position
            item.save(update_fields=["rank", "updated_at"])


def award_achievements(user, score: int):
    """Выдаём все автоматические достижения, порог которых достигнут. Возвращает новые."""
    earned = Achievement.objects.filter(required_score__isnull=False, required_score__lte=score).exclude(
        owners__user=user
    )
    new = []
    for achievement in earned:
        UserAchievement.objects.get_or_create(user=user, achievement=achievement)
        new.append(achievement)
    return new


def get_today_quest() -> DailyQuest:
    """Возвращает задание на сегодня; если его ещё нет — генерирует случайное."""
    today = timezone.localdate()
    target = random.choice(QUEST_TARGETS)
    quest, _ = DailyQuest.objects.get_or_create(
        date=today,
        defaults={"title": f"Набери {target} очков за день", "target_score": target},
    )
    return quest


def quest_progress(user, quest: DailyQuest) -> int:
    """Сколько очков пользователь набрал в день задания (сумма по всем сохранениям)."""
    total = GameSession.objects.filter(user=user, created_at__date=quest.date).aggregate(s=Sum("score"))["s"]
    return total or 0
