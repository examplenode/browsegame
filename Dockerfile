FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Собираем CSS/JS админки в staticfiles/ — их раздаёт whitenoise при DEBUG=0
RUN python manage.py collectstatic --noinput -v 0

EXPOSE 8000

# Миграции + создание администратора (если ещё нет) + запуск сервера
CMD python manage.py migrate --noinput && \
    (python manage.py createsuperuser --noinput || true) && \
    python manage.py runserver 0.0.0.0:8000
