"""Миграция данных: стартовый набор достижений."""
from django.db import migrations

DEFAULT_ACHIEVEMENTS = [
    ("first_save", "Первые шаги", "Сохранить игру впервые", 0),
    ("score_1000", "Тысячник", "Набрать 1000 очков", 1000),
    ("score_5000", "Мастер", "Набрать 5000 очков", 5000),
]


def create(apps, schema_editor):
    Achievement = apps.get_model("game", "Achievement")
    for code, name, description, score in DEFAULT_ACHIEVEMENTS:
        Achievement.objects.get_or_create(
            code=code, defaults={"name": name, "description": description, "required_score": score}
        )


def remove(apps, schema_editor):
    apps.get_model("game", "Achievement").objects.filter(code__in=[a[0] for a in DEFAULT_ACHIEVEMENTS]).delete()


class Migration(migrations.Migration):
    dependencies = [("game", "0001_initial")]
    operations = [migrations.RunPython(create, remove)]
