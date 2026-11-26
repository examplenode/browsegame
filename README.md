# Backend браузерной игры (Django + DRF + PostgreSQL)

## Запуск

```
docker compose up --build
```

* API: http://localhost:8000/api/
* Админка: http://localhost:8000/admin/ (логин `admin`, пароль `admin12345`)

Тесты (внутри контейнера): `docker compose exec web python manage.py test`

## API

| Метод | URL | Доступ | Назначение |
|---|---|---|---|
| POST | /api/auth/register/ | гость | регистрация `{username, password, email}` |
| POST | /api/auth/login/ | гость | получить `access` и `refresh` токены |
| POST | /api/auth/refresh/ | гость | обновить `access` по `refresh` |
| GET/PATCH | /api/profile/ | игрок | свой профиль (avatar, bio, date_of_birth) |
| GET | /api/profiles/<username>/ | гость | публичный профиль |
| POST | /api/game/save/ | игрок | сохранить `{score, level, difficulty, time_played, is_completed, game_state}` |
| GET | /api/game/load/ | игрок | последнее сохранение |
| GET | /api/leaderboard/?difficulty=&date_from=&date_to= | гость | таблица лидеров |
| GET | /api/achievements/ | игрок | мои достижения |
| GET | /api/daily-quest/ | игрок | ежедневное задание и прогресс |

Авторизованные запросы: заголовок `Authorization: Bearer <access>`.
