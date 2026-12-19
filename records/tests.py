"""
執行：python manage.py test
"""
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from education.content import CHECKLIST_ITEMS

from .models import BloodPressureRecord, Challenge722
from .progress import compute_progress


def checklist_post():
    return {f"check_{k}": "on" for k, _ in CHECKLIST_ITEMS}


class RecordTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amy", password="pass12345")
        self.other = User.objects.create_user("bob", password="pass12345")
        self.client.login(username="amy", password="pass12345")
        self.now = timezone.localtime().replace(second=0, microsecond=0)

    def post_record(self, **extra):
        data = {
            "measured_at": self.now.strftime("%Y-%m-%dT%H:%M"),
            "period": "morning",
            "systolic_1": 128, "diastolic_1": 82, "pulse_1": 70,
            "systolic_2": 125, "diastolic_2": 79, "pulse_2": 71,
            **checklist_post(),
        }
        data.update(extra)
        return self.client.post(reverse("records:create"), data)

    def test_login_required(self):
        self.client.logout()
        r = self.client.get(reverse("records:list"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("accounts:login"), r.url)

    def test_two_readings_are_averaged(self):
        r = self.post_record()
        self.assertRedirects(r, reverse("records:list"))
        rec = BloodPressureRecord.objects.get()
        # (128+125)/2 = 126.5 → 127；(82+79)/2 = 80.5 → 81；(70+71)/2 = 70.5 → 71（四捨五入）
        self.assertEqual((rec.systolic, rec.diastolic, rec.pulse), (127, 81, 71))
        self.assertEqual(rec.readings_count, 2)
        self.assertTrue(rec.checklist_done)
        self.assertEqual(rec.user, self.user)

    def test_single_reading(self):
        self.post_record(systolic_2="", diastolic_2="", pulse_2="")
        rec = BloodPressureRecord.objects.get()
        self.assertEqual((rec.systolic, rec.readings_count), (128, 1))

    def test_partial_second_reading_rejected(self):
        r = self.post_record(diastolic_2="", pulse_2="")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(BloodPressureRecord.objects.count(), 0)

    def test_checklist_required(self):
        data = checklist_post()
        data.pop(next(iter(data)))
        r = self.client.post(reverse("records:create"), {
            "measured_at": self.now.strftime("%Y-%m-%dT%H:%M"), "period": "morning",
            "systolic_1": 120, "diastolic_1": 80, "pulse_1": 70, **data})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(BloodPressureRecord.objects.count(), 0)

    def test_checklist_page_skips_inline_checklist(self):
        # 在檢查清單頁全勾後，輸入血壓頁不用再勾一次
        self.client.post(reverse("education:checklist"), {k: "on" for k, _ in CHECKLIST_ITEMS})
        r = self.client.post(reverse("records:create"), {
            "period": "evening",
            "systolic_1": 120, "diastolic_1": 80, "pulse_1": 70})
        self.assertRedirects(r, reverse("records:list"))

    def test_systolic_must_exceed_diastolic(self):
        self.post_record(systolic_1=80, diastolic_1=120, systolic_2="", diastolic_2="", pulse_2="")
        self.assertEqual(BloodPressureRecord.objects.count(), 0)

    def test_out_of_range_rejected(self):
        self.post_record(systolic_1=1200, systolic_2="", diastolic_2="", pulse_2="")
        self.assertEqual(BloodPressureRecord.objects.count(), 0)

    def test_time_defaults_to_now(self):
        # 沒勾「補登」：不管表單送來什麼時間，一律用伺服器的現在時間
        before = timezone.now() - timedelta(minutes=1)
        self.post_record(measured_at="", systolic_2="", diastolic_2="", pulse_2="")
        rec = BloodPressureRecord.objects.get()
        self.assertGreaterEqual(rec.measured_at, before)
        self.assertLessEqual(rec.measured_at, timezone.now())

    def test_backfill_uses_given_time(self):
        past = (self.now - timedelta(days=2)).replace(hour=7, minute=15)
        self.post_record(backfill="on", measured_at=past.strftime("%Y-%m-%dT%H:%M"))
        rec = BloodPressureRecord.objects.get()
        self.assertEqual(timezone.localtime(rec.measured_at), past)

    def test_backfill_requires_time(self):
        r = self.post_record(backfill="on", measured_at="")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "補登紀錄請填寫量測日期與時間")
        self.assertEqual(BloodPressureRecord.objects.count(), 0)

    def test_future_time_rejected(self):
        future = (self.now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        self.post_record(backfill="on", measured_at=future)
        self.assertEqual(BloodPressureRecord.objects.count(), 0)

    def _make(self, user, days_ago, sys=120, dia=80, period="morning"):
        return BloodPressureRecord.objects.create(
            user=user, measured_at=self.now - timedelta(days=days_ago),
            period=period, systolic=sys, diastolic=dia, pulse=70)

    def test_users_only_see_own_records(self):
        self._make(self.user, 0, sys=131)
        theirs = self._make(self.other, 0, sys=177)
        r = self.client.get(reverse("records:list"))
        self.assertContains(r, "131/80")
        self.assertNotContains(r, "177/80")
        # 也不能修改或刪除別人的紀錄
        self.assertEqual(self.client.get(reverse("records:edit", args=[theirs.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("records:delete", args=[theirs.pk])).status_code, 404)

    def test_date_filter_and_csv(self):
        self._make(self.user, 0, sys=141)
        self._make(self.user, 20, sys=151)
        start = (self.now - timedelta(days=3)).date().isoformat()
        r = self.client.get(reverse("records:list"), {"start": start})
        self.assertContains(r, "141/80")
        self.assertNotContains(r, "151/80")
        csv = self.client.get(reverse("records:export"), {"start": start}).content.decode("utf-8-sig")
        self.assertIn("141", csv)
        self.assertNotIn("151", csv)

    def test_722_progress(self):
        self._make(self.user, 0, period="morning")
        self._make(self.user, 0, period="evening")
        self._make(self.user, 1, period="morning")
        self._make(self.user, 10, period="morning")  # 超過 7 天，不算
        r = self.client.get(reverse("records:list"))
        self.assertEqual(r.context["progress"]["done"], 3)

    def test_edit_and_delete(self):
        rec = self._make(self.user, 0)
        self.client.post(reverse("records:edit", args=[rec.pk]), {
            "measured_at": self.now.strftime("%Y-%m-%dT%H:%M"), "period": "evening",
            "systolic": 118, "diastolic": 76, "pulse": 66, "note": "改"})
        rec.refresh_from_db()
        self.assertEqual(rec.systolic, 118)
        self.client.post(reverse("records:delete", args=[rec.pk]))
        self.assertFalse(BloodPressureRecord.objects.exists())


class ChallengeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amy", password="pass12345")
        self.client.login(username="amy", password="pass12345")
        self.today = timezone.localdate()

    def start(self, when="0"):
        r = self.client.post(reverse("records:challenge_start"), {
            "start_when": when, "morning_time": "07:00", "evening_time": "21:30"})
        return Challenge722.objects.latest("created_at"), r

    def rec(self, day_offset, period, sys=120, hour=None):
        hour = hour if hour is not None else (7 if period == "morning" else 21)
        when = timezone.make_aware(timezone.datetime.combine(
            self.today + timedelta(days=day_offset), timezone.datetime.min.time()).replace(hour=hour))
        return BloodPressureRecord.objects.create(
            user=self.user, measured_at=when, period=period,
            systolic=sys, diastolic=80, pulse=70, checklist_done=True)

    def test_start_today_and_tomorrow(self):
        ch, r = self.start("0")
        self.assertRedirects(r, reverse("records:challenge", args=[ch.pk]))
        self.assertEqual(ch.start_date, self.today)
        self.assertEqual(ch.end_date, self.today + timedelta(days=6))
        ch2, _ = self.start("1")
        self.assertEqual(ch2.start_date, self.today + timedelta(days=1))

    def test_progress_counts_only_challenge_window(self):
        ch, _ = self.start("0")
        self.rec(0, "morning")
        self.rec(-1, "morning")             # 挑戰開始前，不算
        self.rec(0, "other", hour=14)       # 「其他時間」不算 722
        p = compute_progress(self.user, ch.start_date)
        self.assertEqual((p["done"], p["total"]), (1, 14))
        self.assertEqual(p["today_no"], 1)
        r = self.client.get(reverse("records:list"))
        self.assertEqual(r.context["panel"], "active")

    def test_missed_slots(self):
        ch = Challenge722.objects.create(user=self.user, start_date=self.today - timedelta(days=2),
                                         morning_time="07:00", evening_time="21:30")
        self.rec(-2, "morning")
        p = compute_progress(self.user, ch.start_date)
        # 前兩天共 4 格，量了 1 格 → 錯過 3 格
        self.assertEqual((p["done"], p["missed"]), (1, 3))

    def test_finished_panel_and_report(self):
        ch = Challenge722.objects.create(user=self.user, start_date=self.today - timedelta(days=8),
                                         morning_time="07:00", evening_time="21:30")
        r1 = self.rec(-8, "morning", sys=130)
        r1.note = "昨晚睡不好"
        r1.save()
        self.rec(-8, "evening", sys=120)
        self.assertEqual(self.client.get(reverse("records:list")).context["panel"], "finished")
        r = self.client.get(reverse("records:challenge_report", args=[ch.pk]))
        self.assertContains(r, "居家血壓 722 量測紀錄")
        self.assertContains(r, "130/80")
        self.assertContains(r, "昨晚睡不好")
        self.assertEqual(r.context["progress"]["avg"]["sys"], 125)

    def test_ics_calendar(self):
        ch = Challenge722.objects.create(user=self.user, start_date=self.today + timedelta(days=1),
                                         morning_time="07:00", evening_time="21:30")
        r = self.client.get(reverse("records:challenge_ics", args=[ch.pk]))
        self.assertEqual(r["Content-Type"], "text/calendar; charset=utf-8")
        body = r.content.decode("utf-8")
        # 7 天 × 2 次 + 一年後提醒 = 15 個事件
        self.assertEqual(body.count("BEGIN:VEVENT"), 15)
        self.assertEqual(body.count("BEGIN:VALARM"), 15)
        # 台北 07:00 = UTC 前一天 23:00
        d = ch.start_date
        self.assertIn(f"DTSTART:{(d - timedelta(days=1)):%Y%m%d}T230000Z", body)
        # 每行不超過 75 bytes、用 CRLF 換行
        for line in body.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)
        self.assertTrue(body.endswith("END:VCALENDAR\r\n"))

    def test_ics_skips_past_slots(self):
        ch = Challenge722.objects.create(user=self.user, start_date=self.today - timedelta(days=3),
                                         morning_time="07:00", evening_time="21:30")
        body = self.client.get(reverse("records:challenge_ics", args=[ch.pk])).content.decode()
        self.assertLess(body.count("BEGIN:VEVENT"), 15)

    def test_other_users_challenge_404(self):
        other = User.objects.create_user("bob", password="pass12345")
        ch = Challenge722.objects.create(user=other, start_date=self.today,
                                         morning_time="07:00", evening_time="21:30")
        for name in ("records:challenge", "records:challenge_ics", "records:challenge_report"):
            self.assertEqual(self.client.get(reverse(name, args=[ch.pk])).status_code, 404, name)


class ChecklistModeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amy", password="pass12345")
        self.client.login(username="amy", password="pass12345")

    def post(self, **extra):
        return self.client.post(reverse("records:create"), {
            "period": "morning", "systolic_1": 120, "diastolic_1": 80, "pulse_1": 70, **extra})

    def test_switches_to_quick_after_three_records(self):
        self.assertEqual(self.client.get(reverse("records:create")).context["checklist_mode"], "full")
        for _ in range(3):
            self.post(**checklist_post())
        self.assertEqual(self.client.get(reverse("records:create")).context["checklist_mode"], "quick")
        # 熟練模式只要一個總確認
        r = self.post(check_all="on")
        self.assertRedirects(r, reverse("records:list"))
        # 沒勾總確認不能存
        r = self.post()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(BloodPressureRecord.objects.count(), 4)


# ----------------------------------------------------------------------
# 拍照辨識（用假的 API 回應測試，不需要真的 Key、也不會連網）
# ----------------------------------------------------------------------
import io as _io
import json as _json
import os as _os
import shutil as _shutil
import subprocess as _subprocess
import urllib.error as _urlerror
from pathlib import Path as _Path
from unittest import mock as _mock

from django.conf import settings as _settings
from django.core.cache import cache as _cache
from django.core.files.uploadedfile import SimpleUploadedFile as _Upload
from django.test import override_settings as _override


def _photo():
    from PIL import Image
    buf = _io.BytesIO()
    Image.new("RGB", (400, 300), (200, 220, 210)).save(buf, "JPEG")
    return _Upload("bp.jpg", buf.getvalue(), content_type="image/jpeg")


def _fake_api(text=None, error=None):
    """取代 urllib.request.urlopen：回傳像 Claude API 的 JSON，或丟出錯誤"""
    def fake(req, timeout=None):
        if error:
            raise error
        body = _json.loads(req.data)
        assert body["messages"][0]["content"][0]["type"] == "image"          # 圖片放在文字前面
        assert req.headers["X-api-key"] == "test-key"
        payload = {"content": [{"type": "text", "text": text}]}
        return _mock.MagicMock(__enter__=lambda s: _io.BytesIO(_json.dumps(payload).encode()),
                               __exit__=lambda *a: False)
    return fake


@_override(VISION_API_KEY="test-key", VISION_PROVIDER="claude", VISION_MODEL="claude-haiku-5-5",
           VISION_DAILY_LIMIT=3)
class VisionTests(TestCase):
    def setUp(self):
        _cache.clear()
        self.user = User.objects.create_user("amy", password="pass12345")
        self.client.login(username="amy", password="pass12345")
        self.url = reverse("records:recognize")

    def post(self, text=None, error=None, photo=None):
        with _mock.patch("records.vision.urllib.request.urlopen", _fake_api(text, error)):
            return self.client.post(self.url, {"photo": photo or _photo()})

    def test_reads_numbers(self):
        r = self.post('{"found": true, "systolic": 128, "diastolic": 82, "pulse": 71, "reason": ""}')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"ok": True, "systolic": 128, "diastolic": 82, "pulse": 71})
        self.assertEqual(BloodPressureRecord.objects.count(), 0)  # 只回傳數字，不會自動存檔

    def test_json_wrapped_in_text_still_parsed(self):
        r = self.post('好的，結果如下：\n{"found": true, "systolic": "135", "diastolic": 88, "pulse": 66}')
        self.assertEqual(r.json()["systolic"], 135)

    def test_not_found_returns_reason(self):
        r = self.post('{"found": false, "systolic": null, "diastolic": null, "pulse": null, "reason": "螢幕反光"}')
        self.assertEqual(r.status_code, 422)
        self.assertIn("螢幕反光", r.json()["error"])

    def test_implausible_values_rejected(self):
        r = self.post('{"found": true, "systolic": 1280, "diastolic": 82, "pulse": 71}')
        self.assertEqual(r.status_code, 422)
        r = self.post('{"found": true, "systolic": 80, "diastolic": 120, "pulse": 71}')
        self.assertEqual(r.status_code, 422)

    def test_not_an_image(self):
        r = self.post("{}", photo=_Upload("x.jpg", b"not an image", content_type="image/jpeg"))
        self.assertEqual(r.status_code, 422)

    def test_api_errors_are_friendly(self):
        err = _urlerror.HTTPError("u", 401, "Unauthorized", {}, None)
        self.assertIn("API Key 無效", self.post(error=err).json()["error"])
        self.assertIn("連不到", self.post(error=_urlerror.URLError("down")).json()["error"])

    def test_daily_limit(self):
        ok = '{"found": true, "systolic": 120, "diastolic": 80, "pulse": 70}'
        for _ in range(3):
            self.assertEqual(self.post(ok).status_code, 200)
        r = self.post(ok)
        self.assertEqual(r.status_code, 429)

    def test_requires_login_and_post(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.post(self.url, {"photo": _photo()}).status_code, 302)

    @_override(VISION_API_KEY="")
    def test_disabled_without_key(self):
        r = self.client.post(self.url, {"photo": _photo()})
        self.assertEqual(r.status_code, 503)
        page = self.client.get(reverse("records:create"))
        self.assertContains(page, "拍照辨識（未設定）")

    def test_form_shows_capture_tools(self):
        page = self.client.get(reverse("records:create"))
        self.assertContains(page, 'capture="environment"')
        self.assertContains(page, "藍牙讀取")
        self.assertNotContains(page, "模擬藍牙血壓計")
        self.assertContains(self.client.get(reverse("records:create") + "?demo=1"), "模擬藍牙血壓計")


def _fake_gemini(text):
    """取代 urlopen：回傳 Gemini generateContent 格式的回應"""
    def fake(req, timeout=None):
        body = _json.loads(req.data)
        parts = body["contents"][0]["parts"]
        assert "inline_data" in parts[0] and parts[0]["inline_data"]["mime_type"] == "image/jpeg"
        assert req.headers["X-goog-api-key"] == "gem-key"
        assert "gemini-3.5-flash-lite:generateContent" in req.full_url
        payload = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        return _mock.MagicMock(__enter__=lambda s: _io.BytesIO(_json.dumps(payload).encode()),
                               __exit__=lambda *a: False)
    return fake


@_override(VISION_API_KEY="gem-key", VISION_PROVIDER="gemini", VISION_MODEL="gemini-3.5-flash-lite",
           VISION_DAILY_LIMIT=30)
class GeminiVisionTests(TestCase):
    def setUp(self):
        _cache.clear()
        User.objects.create_user("amy", password="pass12345")
        self.client.login(username="amy", password="pass12345")

    def test_gemini_reads_numbers(self):
        text = '{"found": true, "systolic": 142, "diastolic": 91, "pulse": 77, "reason": ""}'
        with _mock.patch("records.vision.urllib.request.urlopen", _fake_gemini(text)):
            r = self.client.post(reverse("records:recognize"), {"photo": _photo()})
        self.assertEqual(r.json(), {"ok": True, "systolic": 142, "diastolic": 91, "pulse": 77})

    def test_default_gemini_model_is_fast_lite(self):
        """Flash 實測要 30～60 秒會超過等待上限，預設要用 Flash-Lite"""
        import importlib, os
        from config import settings as cfg
        with _mock.patch.dict(os.environ, {"GEMINI_API_KEY": "x", "VISION_MODEL": "", "VISION_PROVIDER": ""}):
            importlib.reload(cfg)
            self.assertEqual(cfg.VISION_MODEL, "gemini-3.5-flash-lite")
        importlib.reload(cfg)

    def test_timeout_is_logged_and_friendly(self):
        def slow(req, timeout=None):
            raise TimeoutError("timed out")
        with _mock.patch("records.vision.urllib.request.urlopen", slow), \
                self.assertLogs("records.vision", "WARNING") as logs:
            r = self.client.post(reverse("records:recognize"), {"photo": _photo()})
        self.assertIn("連不到辨識服務", r.json()["error"])
        self.assertIn("TimeoutError", logs.output[0])

    def test_http_error_body_is_logged(self):
        import urllib.error
        def bad(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {},
                                         _io.BytesIO(b'{"error": {"message": "model not found"}}'))
        with _mock.patch("records.vision.urllib.request.urlopen", bad), \
                self.assertLogs("records.vision", "WARNING") as logs:
            r = self.client.post(reverse("records:recognize"), {"photo": _photo()})
        self.assertIn("（404）", r.json()["error"])
        self.assertIn("model not found", logs.output[0])
        self.assertNotIn("gem-key", logs.output[0])

    def test_free_tier_privacy_notice(self):
        page = self.client.get(reverse("records:create"))
        self.assertContains(page, "Google Gemini")
        self.assertContains(page, "免費方案")
        self.assertContains(page, "不要拍到臉或證件")


class SecretsAndJsTests(TestCase):
    def test_no_api_key_in_source(self):
        """程式碼裡不能寫死 API Key（.env 不算，它不會進 GitHub）"""
        root = _Path(_settings.BASE_DIR)
        skip_dirs = {".git", ".venv", "media", "staticfiles", "__pycache__", "node_modules"}
        for path in root.rglob("*"):
            if path.is_dir() or path.name == ".env" or skip_dirs & set(path.relative_to(root).parts):
                continue
            if path.suffix not in {".py", ".html", ".js", ".md", ".txt", ".yml", ".example", ".css"}:
                continue
            # 字串拆開寫，避免這個測試檔自己被掃到
            self.assertNotIn("sk-" + "ant-", path.read_text(encoding="utf-8", errors="ignore"), str(path))

    def test_env_is_gitignored(self):
        lines = (_Path(_settings.BASE_DIR) / ".gitignore").read_text().split()
        self.assertIn(".env", lines)

    def test_bluetooth_parser_js(self):
        """藍牙解析器的 JavaScript 測試（電腦沒有 Node.js 就略過）"""
        node = _shutil.which("node")
        if not node:
            self.skipTest("沒有安裝 Node.js")
        script = _Path(_settings.BASE_DIR) / "records" / "js_tests" / "ble_bp.test.js"
        out = _subprocess.run([node, str(script)], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)


# ---- 單次血壓警語：非常高（> 180/120，AHA）／偏低（< 90/60，AHA） ----
from .alerts import LOW, VERY_HIGH, assess


class BpAlertTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amy", password="pass12345")
        self.client.login(username="amy", password="pass12345")

    def post(self, sys1, dia1, sys2=None, dia2=None):
        data = {"systolic_1": sys1, "diastolic_1": dia1, "pulse_1": 70, "period": "morning",
                "measured_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"), **checklist_post()}
        if sys2 is not None:
            data.update(systolic_2=sys2, diastolic_2=dia2, pulse_2=70)
        return self.client.post(reverse("records:create"), data, follow=True)

    def test_thresholds_follow_the_sources(self):
        # 高於 180 或高於 120 才算非常高（等於不算）
        self.assertIsNone(assess(180, 120))
        self.assertEqual(assess(181, 80), VERY_HIGH)
        self.assertEqual(assess(150, 121), VERY_HIGH)
        # 低於 90 或低於 60 才算偏低（等於不算）
        self.assertIsNone(assess(90, 60))
        self.assertEqual(assess(89, 70), LOW)
        self.assertEqual(assess(110, 59), LOW)
        # 一般偏高不跳單次警語（改看 7 天平均）
        self.assertIsNone(assess(150, 95))

    def test_very_high_shows_119_and_retest_after_saving(self):
        r = self.post(190, 110)
        self.assertContains(r, "血壓非常高")
        self.assertContains(r, 'href="tel:119"')
        self.assertContains(r, "至少等 1 分鐘再量一次")
        self.assertContains(r, "休息後再量一次")
        self.assertContains(r, "heart.org")
        # 只顯示一次：重新整理後警語框消失，但紀錄旁的小標籤還在
        r = self.client.get(reverse("records:list"))
        self.assertNotContains(r, "立即撥打 119")
        self.assertContains(r, "非常高")

    def test_low_alert_is_gentle(self):
        r = self.post(85, 55)
        self.assertContains(r, "血壓偏低")
        self.assertContains(r, "沒有不舒服")
        self.assertNotContains(r, "立即撥打 119")

    def test_alert_uses_the_averaged_value(self):
        # 兩遍 185 與 175 → 平均 180，不超過 180，不跳警語
        r = self.post(185, 100, 175, 100)
        self.assertNotContains(r, "血壓非常高")

    def test_normal_reading_has_no_alert(self):
        r = self.post(118, 76)
        self.assertNotContains(r, "bp-alert")

    def test_form_has_hidden_previews_and_thresholds(self):
        r = self.client.get(reverse("records:create"))
        self.assertContains(r, 'data-bp-alert="very_high"')
        self.assertContains(r, 'data-bp-alert="low"')
        self.assertContains(r, '"very_high_sys": 180')


from datetime import datetime as _dt
from zoneinfo import ZoneInfo as _Zone


class DailyReminderTests(TestCase):
    """設定頁「每天提醒量血壓」：產生每天重複（RRULE:FREQ=DAILY）的行事曆提醒"""
    TPE = _Zone("Asia/Taipei")

    def setUp(self):
        self.user = User.objects.create_user("amy", password="pass12345")
        self.client.login(username="amy", password="pass12345")

    def ics(self, **params):
        return self.client.get(reverse("records:daily_ics"), params)

    def test_settings_shows_reminder_with_default_times(self):
        r = self.client.get(reverse("accounts:settings"))
        self.assertContains(r, 'id="reminder"')
        self.assertContains(r, "每天提醒量血壓")
        self.assertContains(r, 'value="07:00"')
        self.assertContains(r, 'value="21:30"')

    def test_default_times_follow_last_722(self):
        Challenge722.objects.create(user=self.user, start_date=timezone.localdate(),
                                    morning_time="06:30", evening_time="22:00")
        r = self.client.get(reverse("accounts:settings"))
        self.assertContains(r, 'value="06:30"')
        self.assertContains(r, 'value="22:00"')

    def test_both_slots_repeat_daily(self):
        fixed = _dt(2026, 12, 15, 10, 0, tzinfo=self.TPE)
        with _mock.patch("django.utils.timezone.now", return_value=fixed):
            r = self.ics(morning="on", morning_time="07:00", evening="on", evening_time="21:30")
        self.assertEqual(r["Content-Type"], "text/calendar; charset=utf-8")
        body = r.content.decode("utf-8")
        self.assertEqual(body.count("BEGIN:VEVENT"), 2)
        self.assertEqual(body.count("RRULE:FREQ=DAILY"), 2)
        self.assertEqual(body.count("BEGIN:VALARM"), 2)
        # 10:00 時早上 7:00 已過 → 從明天開始：台北 12/16 07:00 = UTC 12/15 23:00
        self.assertIn("DTSTART:20261215T230000Z", body)
        # 晚上 21:30 還沒到 → 今天開始：台北 12/15 21:30 = UTC 13:30
        self.assertIn("DTSTART:20261215T133000Z", body)
        self.assertIn(f"UID:daily-{self.user.pk}-morning@", body)
        for line in body.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)
        self.assertTrue(body.endswith("END:VCALENDAR\r\n"))

    def test_only_one_slot(self):
        body = self.ics(evening="on", evening_time="21:00").content.decode()
        self.assertEqual(body.count("BEGIN:VEVENT"), 1)
        self.assertIn("晚上・睡前", body.replace("\r\n ", ""))

    def test_nothing_checked_goes_back_with_message(self):
        r = self.ics(morning_time="07:00", evening_time="21:30")
        self.assertRedirects(r, reverse("accounts:settings") + "#reminder", fetch_redirect_response=False)
        r = self.client.get(reverse("accounts:settings"))
        self.assertContains(r, "請至少勾選一個提醒時段")

    def test_checked_without_time(self):
        r = self.ics(morning="on", morning_time="")
        self.assertEqual(r.status_code, 302)

    def test_login_required(self):
        self.client.logout()
        r = self.ics(morning="on", morning_time="07:00")
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("accounts:login"), r["Location"])
