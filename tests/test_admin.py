"""7. Административная панель: выгрузка XLSX, модерация, ручная выдача достижений."""
import io
from datetime import datetime

from django.contrib.auth.models import User
from django.test import TestCase
from openpyxl import load_workbook

from game.admin import EXPORT_FIELDS
from game.models import Achievement, GameSession, UserAchievement

from .helpers import PASSWORD, client_for, make_admin, make_user

XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
URL = "/admin/game/gamesession/"


class XlsxExportTests(TestCase):
    def setUp(self):
        self.client = client_for(make_admin())
        self.ivan = GameSession.objects.create(user=make_user("ivan"), score=1200, level=3, difficulty="hard",
                                               time_played=600, is_completed=True)
        self.masha = GameSession.objects.create(user=make_user("masha"), score=50, level=1)

    def export(self, sessions, fields):
        """Отправляет форму выгрузки так же, как кнопка «Скачать XLSX»."""
        return self.client.post(URL, {
            "action": "export_xlsx", "apply": "1",
            "_selected_action": [s.pk for s in sessions], "fields": fields,
        })

    def read(self, response):
        """Открывает XLSX из ответа и возвращает (лист, строки)."""
        sheet = load_workbook(io.BytesIO(response.content)).active
        return sheet, list(sheet.iter_rows(values_only=True))

    def test_field_selection_page(self):
        resp = self.client.post(URL, {"action": "export_xlsx", "_selected_action": [self.ivan.pk]})
        self.assertContains(resp, "Скачать XLSX")
        for key, (label, _) in EXPORT_FIELDS.items():
            self.assertContains(resp, f'value="{key}"')
            self.assertContains(resp, label)

    def test_file_headers(self):
        resp = self.export([self.ivan], ["username", "score"])
        self.assertEqual(resp["Content-Type"], XLSX_TYPE)
        self.assertIn("game_sessions.xlsx", resp["Content-Disposition"])

    def test_only_selected_columns_and_rows(self):
        sheet, rows = self.read(self.export([self.ivan], ["username", "score"]))
        self.assertEqual(sheet.title, "Сессии")
        self.assertEqual(sheet.max_column, 2)  # только 2 выбранные колонки
        self.assertEqual(rows, [("Игрок", "Очки"), ("ivan", 1200)])  # только выбранная сессия, masha нет

    def test_all_columns_structure_and_content(self):
        sheet, rows = self.read(self.export([self.ivan, self.masha], list(EXPORT_FIELDS)))
        self.assertEqual(rows[0], ("Игрок", "Дата", "Очки", "Уровень", "Сложность", "Время в игре, сек", "Пройдена"))
        self.assertEqual(len(rows), 3)  # заголовок + 2 сессии
        ivan_row = next(r for r in rows[1:] if r[0] == "ivan")
        self.assertIsInstance(ivan_row[1], datetime)  # дата — настоящая дата Excel, а не текст
        self.assertEqual(ivan_row[2:], (1200, 3, "Сложный", 600, "да"))

    def test_unknown_field_ignored(self):
        _, rows = self.read(self.export([self.ivan], ["score", "password", "__class__"]))
        self.assertEqual(rows[0], ("Очки",))

    def test_no_fields_no_file(self):
        resp = self.export([self.ivan], [])
        self.assertNotEqual(resp.get("Content-Type"), XLSX_TYPE)
        self.assertEqual(resp.status_code, 302)  # возврат к списку с предупреждением

    def test_regular_user_cannot_export(self):
        resp = client_for(make_user("hacker")).post(URL, {
            "action": "export_xlsx", "apply": "1", "_selected_action": [self.ivan.pk], "fields": ["username"],
        })
        self.assertEqual(resp.status_code, 302)
        self.assertNotEqual(resp.get("Content-Type"), XLSX_TYPE)


class AdminActionsTests(TestCase):
    def setUp(self):
        self.client = client_for(make_admin())
        self.user = make_user("ivan")

    def test_manual_achievement(self):
        achievement = Achievement.objects.get(code="score_5000")
        resp = self.client.post(
            "/admin/game/userachievement/add/", {"user": self.user.pk, "achievement": achievement.pk}
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(UserAchievement.objects.filter(user=self.user, achievement=achievement).exists())

    def test_moderation_clears_profile(self):
        profile = self.user.profile
        profile.bio = "плохой текст"
        profile.save()
        self.client.post("/admin/game/userprofile/", {"action": "clear_content", "_selected_action": [profile.pk]})
        profile.refresh_from_db()
        self.assertEqual(profile.bio, "")

    def test_block_and_unblock(self):
        self.client.post("/admin/auth/user/", {"action": "block_users", "_selected_action": [self.user.pk]})
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.client.post("/admin/auth/user/", {"action": "unblock_users", "_selected_action": [self.user.pk]})
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_password_reset(self):
        new_password = "N3wPassw0rd!77"
        resp = self.client.post(
            f"/admin/auth/user/{self.user.pk}/password/", {"password1": new_password, "password2": new_password}
        )
        self.assertEqual(resp.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        self.assertFalse(self.user.check_password(PASSWORD))

    def test_add_user_creates_profile(self):
        # профиль создаётся сигналом, форма админки не должна создавать второй
        self.client.post("/admin/auth/user/add/", {
            "username": "newbie", "password1": PASSWORD, "password2": PASSWORD, "usable_password": "true",
        })
        self.assertTrue(User.objects.get(username="newbie").profile)
