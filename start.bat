@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Запуск сервера игры. Админка: http://localhost:8000/admin/  (admin / admin12345)
docker compose up --build
pause
