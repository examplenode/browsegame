"""Сериализаторы: преобразование моделей в JSON и проверка входных данных."""
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Achievement, DailyQuest, GameSession, Leaderboard, UserAchievement, UserProfile


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]

    def create(self, validated_data):
        # create_user хеширует пароль — в БД открытый пароль не попадает
        return User.objects.create_user(**validated_data)


class ProfileSerializer(serializers.ModelSerializer):
    """Свой профиль: можно редактировать avatar, bio, date_of_birth и email."""

    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", required=False)

    class Meta:
        model = UserProfile
        fields = ["username", "email", "avatar", "bio", "date_of_birth"]

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        if "email" in user_data:
            instance.user.email = user_data["email"]
            instance.user.save(update_fields=["email"])
        return super().update(instance, validated_data)


class PublicProfileSerializer(serializers.ModelSerializer):
    """Публичный профиль для гостей: без email и даты рождения."""

    username = serializers.CharField(source="user.username")
    best_scores = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = ["username", "avatar", "bio", "best_scores"]

    def get_best_scores(self, obj):
        return {e.difficulty: e.score for e in obj.user.leaderboard.all()}


class GameSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = GameSession
        fields = ["id", "game_state", "score", "level", "difficulty", "time_played", "is_completed", "created_at"]
        read_only_fields = ["id", "created_at"]


class LeaderboardSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username")

    class Meta:
        model = Leaderboard
        fields = ["rank", "username", "score", "difficulty", "date_achieved"]


class AchievementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Achievement
        fields = ["code", "name", "description"]


class UserAchievementSerializer(serializers.ModelSerializer):
    achievement = AchievementSerializer()
    received_at = serializers.DateTimeField(source="created_at")

    class Meta:
        model = UserAchievement
        fields = ["achievement", "received_at"]


class DailyQuestSerializer(serializers.ModelSerializer):
    class Meta:
        model = DailyQuest
        fields = ["date", "title", "target_score"]
