"""Административная панель.

* Выгрузка игровых сессий в XLSX с выбором полей (действие в списке сессий).
* Модерация профилей (очистка bio/аватара).
* Ручное назначение достижений (inline в карточке пользователя и отдельный раздел).
* Управление пользователями и сброс паролей — стандартный UserAdmin Django.

Защита от XSS: шаблоны админки экранируют данные автоматически,
а свой HTML собирается только через format_html (он тоже экранирует аргументы).
"""
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.html import format_html
from openpyxl import Workbook

from .models import Achievement, DailyQuest, GameSession, Leaderboard, UserAchievement, UserProfile


# ---------- Пользователи ----------

class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False


class UserAchievementInline(admin.TabularInline):
    """Здесь администратор вручную выдаёт/забирает достижения."""

    model = UserAchievement
    extra = 1


admin.site.unregister(User)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # Сброс пароля — ссылка «форма смены пароля» на странице пользователя (встроено в UserAdmin).
    inlines = [UserProfileInline, UserAchievementInline]
    actions = ["block_users", "unblock_users"]

    def get_inlines(self, request, obj):
        # На странице создания inline не показываем: профиль создаёт сигнал,
        # иначе форма попытается создать второй профиль (ошибка уникальности).
        return self.inlines if obj else []

    @admin.action(description="Заблокировать выбранных пользователей")
    def block_users(self, request, queryset):
        queryset.update(is_active=False)

    @admin.action(description="Разблокировать выбранных пользователей")
    def unblock_users(self, request, queryset):
        queryset.update(is_active=True)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "avatar_preview", "bio", "date_of_birth"]
    list_select_related = ["user"]  # один JOIN вместо запроса на каждую строку (проблема N+1)
    search_fields = ["user__username", "bio"]
    actions = ["clear_content"]

    @admin.display(description="аватар")
    def avatar_preview(self, obj):
        if not obj.avatar:
            return "—"
        return format_html('<img src="{}" width="40" height="40">', obj.avatar.url)

    @admin.action(description="Модерация: очистить bio и аватар")
    def clear_content(self, request, queryset):
        count = queryset.update(bio="", avatar=None)
        self.message_user(request, f"Очищено профилей: {count}", messages.SUCCESS)


# ---------- Игровые сессии + экспорт в XLSX ----------

# Поля, доступные для выгрузки: ключ -> (заголовок колонки, функция получения значения)
EXPORT_FIELDS = {
    "username": ("Игрок", lambda s: s.user.username),
    "created_at": ("Дата", lambda s: timezone.localtime(s.created_at).replace(tzinfo=None)),
    "score": ("Очки", lambda s: s.score),
    "level": ("Уровень", lambda s: s.level),
    "difficulty": ("Сложность", lambda s: s.get_difficulty_display()),
    "time_played": ("Время в игре, сек", lambda s: s.time_played),
    "is_completed": ("Пройдена", lambda s: "да" if s.is_completed else "нет"),
}


@admin.register(GameSession)
class GameSessionAdmin(admin.ModelAdmin):
    list_display = ["user", "score", "level", "difficulty", "time_played", "is_completed", "created_at"]
    list_select_related = ["user"]
    list_filter = ["difficulty", "is_completed", "created_at"]
    search_fields = ["user__username"]
    actions = ["export_xlsx"]

    @admin.action(description="Выгрузить в XLSX (с выбором полей)")
    def export_xlsx(self, request, queryset):
        # Шаг 2: форма отправлена — формируем файл из отмеченных полей.
        if "apply" in request.POST:
            fields = [f for f in request.POST.getlist("fields") if f in EXPORT_FIELDS]
            if not fields:
                self.message_user(request, "Не выбрано ни одного поля", messages.WARNING)
                return None
            wb = Workbook()
            ws = wb.active
            ws.title = "Сессии"
            ws.append([EXPORT_FIELDS[f][0] for f in fields])
            for session in queryset.select_related("user"):
                ws.append([EXPORT_FIELDS[f][1](session) for f in fields])
            response = HttpResponse(
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
            response["Content-Disposition"] = 'attachment; filename="game_sessions.xlsx"'
            wb.save(response)
            return response

        # Шаг 1: показываем страницу с галочками для выбора полей.
        return render(
            request,
            "admin/game/export_xlsx.html",
            {
                **self.admin_site.each_context(request),
                "title": "Выгрузка игровых сессий в XLSX",
                "queryset": queryset,
                "fields": [(key, label) for key, (label, _) in EXPORT_FIELDS.items()],
                "opts": self.model._meta,
            },
        )


# ---------- Рейтинг, достижения, задания ----------

@admin.register(Leaderboard)
class LeaderboardAdmin(admin.ModelAdmin):
    list_display = ["rank", "user", "score", "difficulty", "date_achieved"]
    list_select_related = ["user"]
    list_filter = ["difficulty"]


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "required_score"]
    prepopulated_fields = {"code": ["name"]}


@admin.register(UserAchievement)
class UserAchievementAdmin(admin.ModelAdmin):
    list_display = ["user", "achievement", "created_at"]
    list_select_related = ["user", "achievement"]
    list_filter = ["achievement"]
    autocomplete_fields = ["user"]


@admin.register(DailyQuest)
class DailyQuestAdmin(admin.ModelAdmin):
    list_display = ["date", "title", "target_score"]
