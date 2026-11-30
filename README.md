# Backend браузерной игры (Django + DRF + PostgreSQL)

## Запуск

```
docker compose up --build
```

* Главная: http://localhost:8000/
* API: http://localhost:8000/api/
* Админка: http://localhost:8000/admin/ (логин `admin`, пароль `admin12345`)

Приложение работает в продакшен-режиме (`DJANGO_DEBUG=0`): своя страница 404, статика через whitenoise.

## Тесты

Автотесты лежат в папке `tests/` (98 тестов, unittest Django + DRF APITestCase).

Внутри Docker:

```
docker compose exec web python manage.py test
```

Без Docker (нужен Python 3.12, база SQLite создаётся автоматически):

```
pip install -r requirements.txt
python manage.py test
```

Подробный вывод — `python manage.py test -v 2`, один файл — `python manage.py test tests.test_security`.

Отчёт о покрытии (нужен пакет coverage):

```
pip install coverage
coverage run --source=game,config manage.py test
coverage report --omit="*/migrations/*"
```

| Файл | Что проверяет |
|---|---|
| `tests/test_models.py` | создание моделей, связи, `created_at`/`updated_at`, уникальность и валидация |
| `tests/test_forms.py` | формы регистрации и входа (сериализаторы DRF + форма входа в админку) |
| `tests/test_views.py` | HTTP-статусы для гостя/игрока/админа, редиректы, CRUD |
| `tests/test_auth.py` | права доступа гостя, игрока и администратора |
| `tests/test_integration.py` | полный цикл: регистрация → игра → сохранение → рейтинг → достижения |
| `tests/test_extra.py` | фильтрация рейтинга, ежедневные задания |
| `tests/test_admin.py` | выгрузка XLSX (колонки, строки, содержимое), действия админки |
| `tests/test_security.py` | SQL-инъекции, XSS, хеширование паролей |
| `tests/test_performance.py` | отсутствие проблемы N+1 |

Результаты ручного тестирования и отчёт о покрытии — в [TESTING.md](TESTING.md).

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
