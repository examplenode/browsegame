"""API-эндпоинты игры.

Уровни доступа:
  * гость (AllowAny)      — регистрация, таблица лидеров, публичный профиль;
  * авторизованный (JWT)  — профиль, сохранения, достижения, ежедневные задания;
  * администратор         — Django Admin (/admin/).
"""
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import GameSession, Leaderboard, UserAchievement, UserProfile
from .serializers import (
    AchievementSerializer,
    DailyQuestSerializer,
    GameSessionSerializer,
    LeaderboardSerializer,
    ProfileSerializer,
    PublicProfileSerializer,
    RegisterSerializer,
    UserAchievementSerializer,
)


class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/ — регистрация нового игрока."""

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class MyProfileView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/profile/ — просмотр и редактирование своего профиля."""

    serializer_class = ProfileSerializer

    def get_object(self):
        return self.request.user.profile


class PublicProfileView(generics.RetrieveAPIView):
    """GET /api/profiles/<username>/ — публичный профиль игрока (доступен гостям)."""

    serializer_class = PublicProfileSerializer
    permission_classes = [AllowAny]

    def get_object(self):
        return get_object_or_404(UserProfile, user__username=self.kwargs["username"])


class SaveGameView(APIView):
    """POST /api/game/save/ — сохранить прогресс. Обновляет рейтинг и выдаёт достижения."""

    def post(self, request):
        serializer = GameSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = serializer.save(user=request.user)
        services.update_leaderboard(session)
        new_achievements = services.award_achievements(request.user, session.score)
        return Response(
            {
                "session": GameSessionSerializer(session).data,
                "new_achievements": AchievementSerializer(new_achievements, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoadGameView(APIView):
    """GET /api/game/load/ — загрузить последнее сохранение."""

    def get(self, request):
        session = GameSession.objects.filter(user=request.user).order_by("-created_at").first()
        if session is None:
            return Response({"detail": "Сохранений нет"}, status=status.HTTP_404_NOT_FOUND)
        return Response(GameSessionSerializer(session).data)


class LeaderboardView(generics.ListAPIView):
    """GET /api/leaderboard/?difficulty=hard&date_from=2026-01-01&date_to=2026-12-31

    Доступна гостям. Фильтры необязательны.
    """

    serializer_class = LeaderboardSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = Leaderboard.objects.select_related("user").order_by("difficulty", "rank")
        params = self.request.query_params
        if params.get("difficulty"):
            qs = qs.filter(difficulty=params["difficulty"])
        if date_from := parse_date(params.get("date_from", "")):
            qs = qs.filter(date_achieved__date__gte=date_from)
        if date_to := parse_date(params.get("date_to", "")):
            qs = qs.filter(date_achieved__date__lte=date_to)
        return qs


class MyAchievementsView(generics.ListAPIView):
    """GET /api/achievements/ — список достижений текущего пользователя."""

    serializer_class = UserAchievementSerializer

    def get_queryset(self):
        return UserAchievement.objects.filter(user=self.request.user).select_related("achievement")


class DailyQuestView(APIView):
    """GET /api/daily-quest/ — задание на сегодня и прогресс игрока."""

    def get(self, request):
        quest = services.get_today_quest()
        progress = services.quest_progress(request.user, quest)
        data = DailyQuestSerializer(quest).data
        data.update({"progress": progress, "is_done": progress >= quest.target_score})
        return Response(data)
