from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

urlpatterns = [
    # Аутентификация (JWT)
    path("auth/register/", views.RegisterView.as_view()),
    path("auth/login/", TokenObtainPairView.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view()),
    # Профили
    path("profile/", views.MyProfileView.as_view()),
    path("profiles/<str:username>/", views.PublicProfileView.as_view()),
    # Сохранения
    path("game/save/", views.SaveGameView.as_view()),
    path("game/load/", views.LoadGameView.as_view()),
    # Рейтинг, достижения, ежедневные задания
    path("leaderboard/", views.LeaderboardView.as_view()),
    path("achievements/", views.MyAchievementsView.as_view()),
    path("daily-quest/", views.DailyQuestView.as_view()),
]
