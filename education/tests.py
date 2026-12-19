from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .content import TOPICS
from .models import Choice, Question


class EducationPageTests(TestCase):
    def test_public_pages_ok(self):
        for name in ["education:home", "education:topics", "education:checklist", "education:qr",
                     "accounts:login", "accounts:signup"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_every_topic_step_renders(self):
        for t in TOPICS:
            for i in range(1, len(t["steps"]) + 1):
                r = self.client.get(reverse("education:topic_step", args=[t["slug"], i]))
                self.assertEqual(r.status_code, 200, f"{t['slug']} {i}")
        self.assertEqual(self.client.get(reverse("education:topic_step", args=["prepare", 99])).status_code, 404)

    def test_topic_marked_done_after_last_step(self):
        t = TOPICS[0]
        self.client.get(reverse("education:topic_step", args=[t["slug"], len(t["steps"])]))
        r = self.client.get(reverse("education:topics"))
        self.assertEqual(r.context["done_count"], 1)


class QuizTests(TestCase):
    def test_seeded_thirty_questions_one_correct_each(self):
        self.assertEqual(Question.objects.count(), 30)

        for q in Question.objects.all():
            with self.subTest(question=q.order):
                self.assertEqual(q.choices.count(), 3)
                self.assertEqual(
                    q.choices.filter(is_correct=True).count(),
                    1,
                )
                self.assertSetEqual(
                    set(q.choices.values_list("label", flat=True)),
                    {"A", "B", "C"},
                )

    def start(self):
        r = self.client.get(reverse("education:quiz_start"))
        self.assertRedirects(r, reverse("education:quiz_question", args=[1]))
        return self.client.session["quiz"]["questions"]

    def test_round_is_five_distinct_questions_with_all_choices(self):
        round_ = self.start()
        self.assertEqual(len(round_), 5)
        self.assertEqual(len({item["id"] for item in round_}), 5)  # 不會重複
        for item in round_:
            q = Question.objects.get(pk=item["id"])
            self.assertCountEqual(item["choices"], q.choices.values_list("pk", flat=True))

    def test_questions_and_choice_positions_are_random(self):
        """抽 40 次：題目組合會變、正確答案出現的位置（A/B/C）也會變"""
        sets, correct_positions = set(), set()
        for _ in range(40):
            for item in self.start():
                correct = Question.objects.get(pk=item["id"]).correct_choice.pk
                correct_positions.add(item["choices"].index(correct))
            sets.add(frozenset(i["id"] for i in self.client.session["quiz"]["questions"]))
        self.assertGreater(len(sets), 1)
        self.assertEqual(correct_positions, {0, 1, 2})

    def test_quiz_flow_scoring(self):
        round_ = self.start()
        q1 = Question.objects.get(pk=round_[0]["id"])
        q2 = Question.objects.get(pk=round_[1]["id"])
        correct_choice = q1.choices.get(is_correct=True)
        wrong_choice = q2.choices.filter(is_correct=False).first()

        # 第一題答對：送出的是選項 id，不是字母
        r = self.client.post(reverse("education:quiz_question", args=[1]),
                             {"choice": correct_choice.pk})
        self.assertContains(r, "正確")

        # 第二題答錯
        r = self.client.post(reverse("education:quiz_question", args=[2]),
                             {"choice": wrong_choice.pk})
        self.assertContains(r, "再複習一下")

        # 畫面上「正確答案是 X」的字母要對應到它實際排在第幾個
        q2_order = round_[1]["choices"]
        no = "123"[q2_order.index(q2.correct_choice.pk)]
        self.assertContains(r, f"正確答案是第 {no} 個：{q2.correct_choice.text}")

        r = self.client.get(reverse("education:quiz_result"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["score"], 1)
        self.assertEqual(r.context["total"], 5)

    def test_choice_from_another_question_is_ignored(self):
        round_ = self.start()
        other = Question.objects.exclude(pk=round_[0]["id"]).first().correct_choice
        self.client.post(reverse("education:quiz_question", args=[1]), {"choice": other.pk})
        self.assertEqual(self.client.session["quiz"]["answers"], {})

    def test_without_round_redirects_to_start(self):
        r = self.client.get(reverse("education:quiz_question", args=[3]))
        self.assertRedirects(r, reverse("education:quiz_start"), fetch_redirect_response=False)
        r = self.client.get(reverse("education:quiz_result"))
        self.assertRedirects(r, reverse("education:quiz_start"), fetch_redirect_response=False)

class SignupTests(TestCase):
    def test_signup_logs_in(self):
        r = self.client.post(reverse("accounts:signup"), {
            "username": "newuser", "password1": "Bp-722-check", "password2": "Bp-722-check"})
        self.assertRedirects(r, reverse("records:list"))
        self.assertTrue(User.objects.filter(username="newuser").exists())

    def test_signup_blocks_external_next(self):
        r = self.client.post(reverse("accounts:signup") + "?next=https://evil.example.com/", {
            "username": "u2", "password1": "Bp-722-check", "password2": "Bp-722-check"})
        self.assertRedirects(r, reverse("records:list"))


class AccountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amy", password="Bp-722-check")

    def test_remember_me_unchecked_expires_on_browser_close(self):
        self.client.post(reverse("accounts:login"), {"username": "amy", "password": "Bp-722-check"})
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_remember_me_checked_keeps_90_days(self):
        self.client.post(reverse("accounts:login"),
                         {"username": "amy", "password": "Bp-722-check", "remember_me": "on"})
        self.assertFalse(self.client.session.get_expire_at_browser_close())
        self.assertEqual(self.client.session.get_expiry_age(), 60 * 60 * 24 * 90)

    def test_password_change_keeps_login(self):
        self.client.login(username="amy", password="Bp-722-check")
        r = self.client.post(reverse("accounts:password_change"), {
            "old_password": "Bp-722-check", "new_password1": "New-pass-722", "new_password2": "New-pass-722"})
        self.assertRedirects(r, reverse("accounts:settings"))
        self.assertEqual(self.client.get(reverse("records:list")).status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-pass-722"))

    def test_delete_account_requires_password_and_cascades(self):
        from records.models import BloodPressureRecord
        from django.utils import timezone
        self.client.login(username="amy", password="Bp-722-check")
        BloodPressureRecord.objects.create(user=self.user, measured_at=timezone.now(),
                                           systolic=120, diastolic=80, pulse=70)
        self.client.post(reverse("accounts:delete"), {"password": "wrong"})
        self.assertTrue(User.objects.filter(username="amy").exists())
        r = self.client.post(reverse("accounts:delete"), {"password": "Bp-722-check"})
        self.assertRedirects(r, reverse("education:home"))
        self.assertFalse(User.objects.filter(username="amy").exists())
        self.assertEqual(BloodPressureRecord.objects.count(), 0)


class HomeTodayTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amy", password="Bp-722-check")

    def test_anonymous_sees_three_steps(self):
        r = self.client.get(reverse("education:home"))
        self.assertContains(r, "學怎麼量")
        self.assertNotIn("today", r.context)

    def test_logged_in_today_card(self):
        from django.utils import timezone
        from records.models import BloodPressureRecord
        self.client.login(username="amy", password="Bp-722-check")
        r = self.client.get(reverse("education:home"))
        self.assertIsNone(r.context["today"]["morning"])
        BloodPressureRecord.objects.create(user=self.user, measured_at=timezone.now(), period="morning",
                                           systolic=118, diastolic=76, pulse=70)
        r = self.client.get(reverse("education:home"))
        self.assertEqual(r.context["today"]["morning"].systolic, 118)
        self.assertContains(r, "118/76")

    def test_nav_highlight(self):
        self.assertEqual(self.client.get(reverse("education:topics")).context["nav_active"], "learn")
        self.assertEqual(self.client.get(reverse("education:quiz_start"), follow=True).context["nav_active"], "learn")
        self.client.login(username="amy", password="Bp-722-check")
        self.assertEqual(self.client.get(reverse("records:create")).context["nav_active"], "record")
        self.assertEqual(self.client.get(reverse("records:list")).context["nav_active"], "records")
        self.assertEqual(self.client.get(reverse("accounts:settings")).context["nav_active"], "me")


class QuizRefreshTests(TestCase):
    """0003_refresh_quiz 與複習主題對應"""

    def test_migrated_db_has_current_quiz(self):
        # 測試資料庫會跑完全部 migration（0002 → 0003），題目應該是 0002 的 QUIZ，而且沒有重複
        from importlib import import_module
        quiz = import_module("education.migrations.0002_seed_quiz").QUIZ
        self.assertEqual(Question.objects.count(), len(quiz))
        self.assertEqual(sorted(Question.objects.values_list("order", flat=True)),
                         sorted(q["order"] for q in quiz))

    def test_review_topic_alias(self):
        from .content import review_topic
        self.assertEqual(review_topic("record")["slug"], "steps")
        self.assertEqual(review_topic("prepare")["slug"], "prepare")
        self.assertIsNone(review_topic("lifestyle"))

    def test_wrong_answer_on_unmapped_topic_has_no_review_button(self):
        q = Question.objects.filter(topic_slug="lifestyle").first()
        if q is None:
            self.skipTest("題庫沒有 lifestyle 題目")
        # 直接指定這次測驗只有這一題
        session = self.client.session
        session["quiz"] = {"questions": [{"id": q.pk, "choices": list(q.choices.values_list("pk", flat=True))}],
                           "answers": {}}
        session.save()
        wrong = q.choices.filter(is_correct=False).first()
        r = self.client.post(reverse("education:quiz_question", args=[1]), {"choice": wrong.pk})
        self.assertContains(r, "再複習一下")
        self.assertNotContains(r, "返回重新複習")
        self.assertEqual(self.client.get(reverse("education:home")).context["quiz_count"], len(
            __import__("importlib").import_module("education.migrations.0002_seed_quiz").QUIZ))


# ----------------------------------------------------------------------
# 後台上傳圖片
# ----------------------------------------------------------------------
import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.forms.models import inlineformset_factory
from django.test import override_settings

TMP_MEDIA = tempfile.mkdtemp()


def png_file(name="test.png"):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (20, 10), (14, 124, 128)).save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ImageUploadTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.admin = User.objects.create_superuser("boss", password="Bp-722-check")
        self.client.login(username="boss", password="Bp-722-check")

    def test_admin_upload_replaces_step_illustration_and_delete_restores(self):
        from .models import StepImage
        url = reverse("education:topic_step", args=["posture", 1])
        self.assertContains(self.client.get(url), "<svg")  # 原本是 SVG 示意圖

        r = self.client.post(reverse("admin:education_stepimage_add"),
                             {"page": "posture:1", "image": png_file(), "alt": "正確坐姿照片"})
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["adminform"].form.errors)
        img = StepImage.objects.get()
        self.assertEqual((img.topic_slug, img.step), ("posture", 1))

        r = self.client.get(url)
        self.assertContains(r, img.image.url)
        self.assertContains(r, 'alt="正確坐姿照片"')

        path = img.image.path
        img.delete()
        import os
        self.assertFalse(os.path.exists(path))  # 檔案也一起刪掉
        self.assertContains(self.client.get(url), "<svg")

    def test_same_page_only_one_image(self):
        from .admin import StepImageForm
        from .models import StepImage
        StepImage.objects.create(topic_slug="722", step=1, image=png_file())
        form = StepImageForm(data={"page": "722:1"}, files={"image": png_file()})
        self.assertFalse(form.is_valid())

    def test_rejects_non_image_and_svg(self):
        from .admin import StepImageForm
        fake = SimpleUploadedFile("evil.png", b"<script>alert(1)</script>", content_type="image/png")
        self.assertFalse(StepImageForm(data={"page": "722:1"}, files={"image": fake}).is_valid())
        svg = SimpleUploadedFile("x.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", content_type="image/svg+xml")
        self.assertFalse(StepImageForm(data={"page": "722:1"}, files={"image": svg}).is_valid())

    def test_size_limit(self):
        from django.core.exceptions import ValidationError

        from .models import validate_image_size

        class Big:
            size = 6 * 1024 * 1024
        with self.assertRaises(ValidationError):
            validate_image_size(Big())

    def test_question_image_shows_in_quiz(self):
        q = Question.objects.order_by("order").first()
        q.image = png_file("q.png")
        q.image_alt = "壓脈帶位置"
        q.save()
        session = self.client.session
        session["quiz"] = {"questions": [{"id": q.pk, "choices": list(q.choices.values_list("pk", flat=True))}],
                           "answers": {}}
        session.save()
        r = self.client.get(reverse("education:quiz_question", args=[1]))
        self.assertContains(r, q.image.url)
        self.assertContains(r, 'alt="壓脈帶位置"')


class OneCorrectChoiceTests(TestCase):
    def formset(self, flags):
        from .admin import OneCorrectChoiceFormSet
        FS = inlineformset_factory(Question, Choice, formset=OneCorrectChoiceFormSet,
                                   fields=("label", "text", "is_correct"), extra=0)
        q, _ = Question.objects.get_or_create(order=999, defaults={"text": "測試", "explanation": "說明"})
        data = {"choices-TOTAL_FORMS": str(len(flags)), "choices-INITIAL_FORMS": "0"}
        for i, ok in enumerate(flags):
            data[f"choices-{i}-label"] = "ABC"[i]
            data[f"choices-{i}-text"] = f"選項{i}"
            if ok:
                data[f"choices-{i}-is_correct"] = "on"
        return FS(data, instance=q, prefix="choices")

    def test_exactly_one_correct(self):
        self.assertTrue(self.formset([True, False, False]).is_valid())
        self.assertFalse(self.formset([True, True, False]).is_valid())
        self.assertFalse(self.formset([False, False, False]).is_valid())
        self.assertFalse(self.formset([True]).is_valid())


# ----------------------------------------------------------------------
# 語音朗讀、靜坐倒數、加到主畫面（PWA）
# ----------------------------------------------------------------------
class AccessibilityAndPwaTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amy", password="Bp-722-check")

    def test_speak_buttons_on_learning_and_quiz(self):
        r = self.client.get(reverse("education:topic_step", args=["posture", 1]))
        self.assertContains(r, 'data-speak-target=".step-read"')
        self.client.get(reverse("education:quiz_start"))
        r = self.client.get(reverse("education:quiz_question", args=[1]))
        self.assertContains(r, "朗讀題目和選項")
        # 朗讀文字包含畫面上的選項編號 1／2／3 與選項內容
        for c in r.context["choices"]:
            self.assertIn(f"{c['no']}，{c['text']}。", r.context["choices_speech"])

    def test_rest_timer_on_checklist_and_record_form(self):
        r = self.client.get(reverse("education:checklist"))
        self.assertContains(r, 'data-check="rested"')
        self.assertContains(r, "rest_timer.js")
        self.client.login(username="amy", password="Bp-722-check")
        r = self.client.get(reverse("records:create"))
        self.assertContains(r, 'data-check="check_rested"')   # 新手模式：時間到自動勾「靜坐 5 分鐘」
        # 剛在檢查清單頁完成過 → 量血壓頁不再顯示倒數
        from education.content import CHECKLIST_ITEMS
        self.client.post(reverse("education:checklist"), {k: "on" for k, _ in CHECKLIST_ITEMS})
        self.assertNotContains(self.client.get(reverse("records:create")), "data-rest-timer")

    def test_manifest_and_icons(self):
        import json
        from pathlib import Path
        from django.conf import settings
        r = self.client.get("/manifest.webmanifest")
        self.assertEqual(r["Content-Type"], "application/manifest+json")
        data = json.loads(r.content)
        self.assertEqual(data["display"], "standalone")
        self.assertEqual(data["start_url"], "/")
        self.assertIn("maskable", {i.get("purpose") for i in data["icons"]})
        for icon in data["icons"]:  # 圖示檔案真的存在、尺寸正確
            from PIL import Image
            path = Path(settings.BASE_DIR) / "static" / icon["src"].split("/static/", 1)[1]
            w, h = Image.open(path).size
            self.assertEqual(f"{w}x{h}", icon["sizes"])
        self.assertContains(self.client.get(reverse("education:home")), 'rel="manifest"')

    def test_service_worker_at_root_and_does_not_cache_pages(self):
        r = self.client.get("/sw.js")
        self.assertTrue(r["Content-Type"].startswith("application/javascript"))
        self.assertIn("no-cache", r.get("Cache-Control", ""))
        js = r.content.decode()
        self.assertIn('req.mode === "navigate"', js)       # 網頁一律向伺服器要
        self.assertIn('startsWith("/static/")', js)         # 只快取公開檔案
        self.assertEqual(self.client.get("/offline/").status_code, 200)


# ----------------------------------------------------------------------
# AI 預錄語音（generate_speech）：用假的 Gemini 回應，寫到暫存資料夾
# ----------------------------------------------------------------------
import base64 as _b64
import json as _json
import urllib.error as _uerr
import wave as _wave
from io import BytesIO as _BytesIO, StringIO as _StringIO
from pathlib import Path as _Path
from unittest import mock as _mock

from django.core.management import call_command as _call


def _wav_bytes(seconds=0.3, rate=24000):
    buf = _BytesIO()
    with _wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"\x00\x01" * int(rate * seconds))
    return buf.getvalue()


def _fake_response(payload):
    return _mock.MagicMock(__enter__=lambda s: _BytesIO(_json.dumps(payload).encode()),
                           __exit__=lambda *a: False)


def _fake_tts(calls):
    """新版 Interactions API 的回應格式"""
    def fake(req, timeout=None):
        body = _json.loads(req.data)
        calls.append(body["input"][0]["content"][0]["text"])
        assert req.full_url.endswith("/v1beta/interactions")
        assert body["generation_config"]["speech_config"][0]["voice"]
        return _fake_response({"steps": [{"type": "model_output", "content": [
            {"type": "audio", "data": _b64.b64encode(_wav_bytes()).decode()}]}]})
    return fake


class SpeechTests(TestCase):
    def setUp(self):
        self.tmp = _Path(tempfile.mkdtemp())
        self.patches = [_mock.patch("education.speech.SPEECH_DIR", self.tmp),
                        _mock.patch("education.management.commands.generate_speech.SPEECH_DIR", self.tmp),
                        _mock.patch("education.management.commands.generate_speech.time.sleep", lambda s: None)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cmd(self, *args, fake=None):
        out = _StringIO()
        with self.settings(GEMINI_API_KEY="gem-key"), \
                _mock.patch("education.management.commands.generate_speech.urllib.request.urlopen", fake):
            _call("generate_speech", *args, stdout=out)
        return out.getvalue()

    def test_dry_run_counts_all_fixed_texts(self):
        from .speech import all_texts
        out = self.run_cmd("--dry-run")
        self.assertIn(f"還缺 {len(all_texts())} 段", out)
        self.assertGreater(len(all_texts()), 150)  # 衛教 26＋題庫 30 題（題目、解說、選項）＋清單＋短句

    def test_generates_mp3_then_skips_existing(self):
        calls = []
        out = self.run_cmd("--limit", "5", fake=_fake_tts(calls))
        self.assertEqual(len(calls), 5)
        mp3s = list(self.tmp.glob("*.mp3"))
        self.assertEqual(len(mp3s), 5)
        self.assertTrue(mp3s[0].read_bytes()[:3] in (b"ID3",) or mp3s[0].read_bytes()[0] == 0xFF)  # MP3 檔頭
        self.assertTrue((self.tmp / "index.json").exists())
        calls2 = []
        self.run_cmd("--limit", "5", fake=_fake_tts(calls2))
        self.assertTrue(set(calls).isdisjoint(calls2))  # 已經有的不會再產生

    @staticmethod
    def _quota_body(per_day, retry="3s", limit="10"):
        quota_id = "GenerateRequestsPerDayPerProjectPerModel-FreeTier" if per_day else "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"
        return _json.dumps({"error": {"code": 429, "details": [
            {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
             "violations": [{"quotaId": quota_id, "quotaValue": limit}]},
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry}]}}).encode()

    def test_per_day_quota_stops_with_clear_message(self):
        from django.core.management.base import CommandError
        body = self._quota_body(per_day=True)
        def fake(req, timeout=None):
            raise _uerr.HTTPError(req.full_url, 429, "quota", {}, _BytesIO(body))
        with self.assertRaises(CommandError) as cm:
            self.run_cmd(fake=fake)
        self.assertIn("今天的免費額度用完", str(cm.exception))
        self.assertIn("上限 10 次", str(cm.exception))
        self.assertIn("--engine macos", str(cm.exception))

    def test_per_minute_quota_waits_then_continues(self):
        state = {"n": 0}
        ok = _fake_tts([])
        body = self._quota_body(per_day=False)
        def fake(req, timeout=None):
            state["n"] += 1
            if state["n"] == 2:   # 第 2 次呼叫遇到「每分鐘」額度 → 等一下再試
                raise _uerr.HTTPError(req.full_url, 429, "quota", {}, _BytesIO(body))
            return ok(req, timeout)
        out = self.run_cmd("--limit", "3", fake=fake)
        self.assertIn("每分鐘的額度用完", out)
        self.assertEqual(len(list(self.tmp.glob("*.mp3"))), 3)

    def test_quota_on_generate_content_path_is_handled(self):
        """先前的 bug：舊版 API 路徑遇到 429 會直接當掉"""
        from django.core.management.base import CommandError
        body = self._quota_body(per_day=True)
        def fake(req, timeout=None):
            if req.full_url.endswith("/interactions"):
                raise _uerr.HTTPError(req.full_url, 404, "nf", {}, _BytesIO(b"{}"))
            raise _uerr.HTTPError(req.full_url, 429, "quota", {}, _BytesIO(body))
        with self.assertRaises(CommandError) as cm:
            self.run_cmd(fake=fake)
        self.assertIn("今天的免費額度用完", str(cm.exception))

    def test_parse_mac_voices_and_pick_best(self):
        from .management.commands.generate_speech import best_mac_voice, parse_say_voices
        out = ("Samantha            en_US    # Hello, my name is Samantha.\n"
               "Meijia              zh_TW    # 您好，我叫美佳。\n"
               "Meijia (Enhanced)   zh_TW    # 您好，我叫美佳。\n"
               "Tingting            zh_CN    # 你好，我叫婷婷。\n")
        voices = parse_say_voices(out)
        self.assertEqual([v[0] for v in voices], ["Meijia", "Meijia (Enhanced)", "Tingting"])
        self.assertEqual(best_mac_voice(voices), "Meijia (Enhanced)")

    def test_mac_engine_uses_say(self):
        from .management.commands import generate_speech as gs
        calls = []
        def fake_run(cmd, **kw):
            if cmd[:3] == ["say", "-v", "?"]:
                return _mock.MagicMock(stdout="Meijia (Premium)   zh_TW    # 您好\n")
            calls.append(cmd)
            _Path(cmd[cmd.index("-o") + 1]).write_bytes(_wav_bytes())
            return _mock.MagicMock()
        with _mock.patch.object(gs.shutil, "which", return_value="/usr/bin/say"), \
                _mock.patch.object(gs.subprocess, "run", fake_run):
            out = self.run_cmd("--engine", "macos", "--limit", "2")
        self.assertIn("Mac：Meijia (Premium)", out)
        self.assertEqual(len(calls), 2)
        self.assertIn("--data-format=LEI16@24000", calls[0])
        self.assertEqual(len(list(self.tmp.glob("*.mp3"))), 2)

    def test_falls_back_to_generate_content_format(self):
        pcm = b"\x00\x01" * 2400
        def fake(req, timeout=None):
            if req.full_url.endswith("/interactions"):
                raise _uerr.HTTPError(req.full_url, 404, "not found", {}, None)
            body = _json.loads(req.data)
            assert body["generationConfig"]["responseModalities"] == ["AUDIO"]
            return _fake_response({"candidates": [{"content": {"parts": [{"inlineData": {
                "mimeType": "audio/L16;codec=pcm;rate=24000", "data": _b64.b64encode(pcm).decode()}}]}}]})
        self.run_cmd("--limit", "1", fake=fake)
        self.assertEqual(len(list(self.tmp.glob("*.mp3"))), 1)

    def test_playlist_only_when_every_clip_exists(self):
        from .speech import clip_path, playlist
        clip_path("甲").write_bytes(b"x")
        self.assertEqual(playlist(["甲", "乙"]), "")           # 缺一段 → 整段改用手機語音
        clip_path("乙").write_bytes(b"x")
        self.assertEqual(len(playlist(["甲", "乙"]).split()), 2)

    def test_pages_use_clips_in_displayed_order(self):
        from .content import TOPIC_BY_SLUG
        from .speech import NUMBERS, clip_path, clip_url
        step = TOPIC_BY_SLUG["posture"]["steps"][0]
        for t in (step["title"], step["body"]):
            clip_path(t).write_bytes(b"x")
        r = self.client.get(reverse("education:topic_step", args=["posture", 1]))
        self.assertContains(r, f'data-speak-audio="{clip_url(step["title"])} {clip_url(step["body"])}"')

        self.client.get(reverse("education:quiz_start"))
        item = self.client.session["quiz"]["questions"][0]
        q = Question.objects.get(pk=item["id"])
        by_id = {c.pk: c for c in q.choices.all()}
        texts = [q.text]
        for i, cid in enumerate(item["choices"]):
            texts += [NUMBERS[i], by_id[cid].text]
        for t in texts:
            clip_path(t).write_bytes(b"x")
        r = self.client.get(reverse("education:quiz_question", args=[1]))
        self.assertEqual(r.context["question_audio"].split(), [clip_url(t) for t in texts])


# ---- 上台 Demo（demo.sh）：關掉 DEBUG 後的錯誤頁、圖片、網址設定 ----
import os as _os
import stat as _stat
import subprocess as _sp
import sys as _sys

from django.template.loader import render_to_string as _render


class DemoModeTests(TestCase):
    @override_settings(DEBUG=False)
    def test_404_is_friendly(self):
        r = self.client.get("/no-such-page/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "找不到這個頁面", status_code=404)
        self.assertNotContains(r, "Traceback", status_code=404)

    def test_500_page_renders_without_request(self):
        # 500 頁不繼承 base.html，沒有 request 也要能顯示
        html = _render("500.html")
        self.assertIn("系統暫時出了點問題", html)

    def test_csrf_failure_page_is_friendly(self):
        client = self.client_class(enforce_csrf_checks=True)
        r = client.post(reverse("accounts:login"), {"username": "a", "password": "b"})
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, "這個頁面開太久了", status_code=403)

    def test_media_is_served_without_path_escape(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        with open(_os.path.join(tmp, "a.txt"), "w") as f:
            f.write("ok")
        with override_settings(MEDIA_ROOT=tmp):
            self.assertEqual(self.client.get("/media/a.txt").status_code, 200)
            for bad in ("/media/../manage.py", "/media/%2e%2e/manage.py", "/media/..%2fmanage.py"):
                self.assertIn(self.client.get(bad).status_code, (400, 404), bad)  # 不能讀到媒體資料夾以外的檔案

    def test_demo_script_is_valid_and_executable(self):
        path = settings_base() / "demo.sh"
        self.assertTrue(path.stat().st_mode & _stat.S_IXUSR, "demo.sh 要有執行權限")
        self.assertEqual(_sp.run(["bash", "-n", str(path)]).returncode, 0)
        text = path.read_text(encoding="utf-8")
        self.assertIn("DJANGO_DEBUG=0", text)
        self.assertIn(".demo", text)

    def test_demo_settings_accept_tunnel_url(self):
        """用 demo.sh 的環境變數另外開一個 Python，模擬從 Tunnel 網址進來"""
        env = dict(_os.environ,
                   DJANGO_DEBUG="0", DJANGO_SECRET_KEY="test-" + "x" * 50,
                   DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,.trycloudflare.com",
                   DJANGO_CSRF_TRUSTED_ORIGINS="https://*.trycloudflare.com",
                   DJANGO_SSL_REDIRECT="0", DJANGO_SERVE_MEDIA="1",
                   DJANGO_SETTINGS_MODULE="config.settings")
        code = r'''
import django; django.setup()
from django.conf import settings
from django.db import connection
from django.test import Client
from django.test.utils import setup_test_environment
setup_test_environment(); connection.creation.create_test_db(verbosity=0)
assert not settings.DEBUG and settings.SERVE_MEDIA
c = Client(HTTP_HOST="abc-def.trycloudflare.com", HTTP_X_FORWARDED_PROTO="https")
r = c.get("/"); assert r.status_code == 200, r.status_code
r = c.get("/qr/"); assert b"https://abc-def.trycloudflare.com/" in r.content
r = Client(HTTP_HOST="evil.example.com").get("/"); assert r.status_code == 400, r.status_code
c = Client(enforce_csrf_checks=True, HTTP_HOST="abc-def.trycloudflare.com", HTTP_X_FORWARDED_PROTO="https")
c.get("/accounts/login/"); token = c.cookies["csrftoken"].value
r = c.post("/accounts/login/", {"username": "x", "password": "y", "csrfmiddlewaretoken": token},
           HTTP_ORIGIN="https://abc-def.trycloudflare.com")
assert r.status_code == 200, r.status_code   # 帳密錯但 CSRF 通過 → 回到登入頁
print("OK")
'''
        r = _sp.run([_sys.executable, "-c", code], cwd=settings_base(), env=env,
                    capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertIn("OK", r.stdout)


def settings_base():
    from django.conf import settings
    return _Path(settings.BASE_DIR)


# ---- v15 介面：圖示、配色、文案 ----
import re as _re


class InterfaceStyleTests(TestCase):
    EMOJI = _re.compile("[\U0001F300-\U0001FAFF☀-➿⬆⭐]")

    def test_templates_use_icons_not_emoji(self):
        """畫面上的圖示統一用 {% icon %}，不再用各平台長得不一樣的 emoji"""
        base = settings_base()
        found = []
        for path in base.glob("**/templates/**/*.html"):
            if ".venv" in path.parts:
                continue
            for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if self.EMOJI.search(line.replace("✓", "").replace("✗", "")):
                    found.append(f"{path.relative_to(base)}:{i}")
        self.assertEqual(found, [], "這些地方還有 emoji")

    def test_unknown_icon_name_fails_loudly(self):
        from django.template import Template, TemplateSyntaxError, Context
        with self.assertRaises(TemplateSyntaxError):
            Template('{% load ui %}{% icon "no-such-icon" %}').render(Context())

    def test_colours_meet_wcag_aa(self):
        """按鈕是白字放在 --primary 上：對比要 ≥ 4.5（WCAG 2.1 AA，一般文字）"""
        css = (settings_base() / "static/css/site.css").read_text(encoding="utf-8")

        def var(name):
            return _re.search(rf"--{name}:\s*(#[0-9a-fA-F]{{6}})", css).group(1)

        def lum(hexc):
            vals = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            vals = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in vals]
            return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]

        def contrast(a, b):
            la, lb = sorted((lum(a), lum(b)), reverse=True)
            return (la + 0.05) / (lb + 0.05)

        self.assertGreaterEqual(contrast(var("primary"), "#ffffff"), 4.5)   # 按鈕白字、頂部列白字
        self.assertGreaterEqual(contrast(var("primary"), var("bg")), 4.5)   # 連結文字
        self.assertGreaterEqual(contrast(var("ink"), var("bg")), 4.5)       # 標題

    def test_settings_page_title_is_plain_text(self):
        user = User.objects.create_user("t", password="pw-12345678")
        self.client.force_login(user)
        html = self.client.get(reverse("accounts:settings")).content.decode()
        title = _re.search(r"<title>(.*?)</title>", html, _re.S).group(1)
        self.assertNotIn("<script", title)
        self.assertNotIn("AI", html.split("<main")[1].split("</main>")[0])   # 畫面上不出現系統用語

    def test_every_title_block_is_plain_text(self):
        """{% block title %} 裡放了 <script> 等標籤，瀏覽器分頁會直接顯示成文字"""
        from django.conf import settings as dj
        root = _Path(dj.BASE_DIR)
        bad = []
        for f in root.glob("**/templates/**/*.html"):
            if ".venv" in f.parts:
                continue
            for m in _re.finditer(r"{% block title %}(.*?){% endblock %}", f.read_text(encoding="utf-8"), _re.S):
                if "<" in m.group(1) or "\n" in m.group(1):
                    bad.append(str(f.relative_to(root)))
        self.assertEqual(bad, [])

    def _win(self, name):
        from django.conf import settings as dj
        return (_Path(dj.BASE_DIR) / name).read_bytes()

    def test_windows_bat_files_are_ascii_wrappers(self):
        """cmd.exe 會把批次檔裡的 UTF-8 中文切壞（'…' is not recognized），所以 .bat 只放英文、轉呼叫 PowerShell"""
        for bat, ps1 in (("update_windows.bat", "update.ps1"), ("start_windows.bat", "start.ps1")):
            raw = self._win(bat)
            raw.decode("ascii")                                         # 只能有英文
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))       # 每一行都是 CRLF
            self.assertIn(f"-ExecutionPolicy Bypass -File \"%~dp0windows\\{ps1}\"".encode(), raw)
        attrs = self._win(".gitattributes").decode()
        self.assertIn("*.bat text eol=crlf", attrs)
        self.assertIn("*.ps1 text eol=crlf", attrs)

    def test_windows_ps1_encoding(self):
        """Windows PowerShell 5.1 要有 BOM 才會把檔案當 UTF-8 讀，中文訊息才不會變亂碼"""
        for name in ("windows/update.ps1", "windows/start.ps1", "windows/_common.ps1"):
            raw = self._win(name)
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), name)
            self.assertNotIn(b"\n", raw.replace(b"\r\n", b""), name)

    def test_windows_update_steps_are_safe(self):
        text = self._win("windows/update.ps1").decode("utf-8-sig")
        for step in ("git pull --ff-only", "-m venv .venv", "pip install", "-r windows\\requirements.txt",
                     "manage.py migrate --noinput", "manage.py check", "Restart-Site", "Ensure-Admin $PSCommandPath"):
            self.assertIn(step, text)
        for danger in ("reset --hard", "Remove-Item", "db.sqlite3"):
            self.assertNotIn(danger, text)                              # 不會刪資料或蓋掉本機修改

    def test_windows_serve_is_safe_mode(self):
        """windows/serve.py：跟 demo.sh 一樣用安全模式，只聽 127.0.0.1（讓 Tailscale Funnel 轉進來）"""
        text = self._win("windows/serve.py").decode("utf-8")
        for need in ('"DJANGO_DEBUG", "0"', '"localhost,127.0.0.1,.ts.net"', '"https://*.ts.net"',
                     '"DJANGO_SSL_REDIRECT", "0"', 'host="127.0.0.1"', "from waitress import serve",
                     '"migrate"', '"collectstatic"', "parent.parent"):
            self.assertIn(need, text)
        self.assertNotIn("0.0.0.0", text)
        reqs = self._win("windows/requirements.txt").decode()
        for pkg in ("-r ../requirements.txt", "waitress", "whitenoise"):
            self.assertIn(pkg, reqs)

    def test_windows_task_points_to_this_folder(self):
        """工作排程器 BPHelper 要改成指向新資料夾，只改動作、不重建工作"""
        text = self._win("windows/_common.ps1").decode("utf-8-sig")
        self.assertIn("$TaskName = 'BPHelper'", text)
        self.assertIn("windows\\serve.py", text)
        self.assertIn("Set-ScheduledTask -TaskName $TaskName -Action $action", text)
        self.assertNotIn("Unregister-ScheduledTask", text)
        self.assertIn('"`"$scriptPath`""', text)                     # 提權後重新執行的是呼叫的那支腳本

    def test_page_loading_indicator(self):
        """換頁時的「載入中…」：每頁都有載入，JS 行為用 Node 測（電腦沒有 Node.js 就只檢查有載入）"""
        import shutil, subprocess
        from django.conf import settings as dj
        html = self.client.get(reverse("education:home")).content.decode()
        self.assertIn("js/loading.js", html)
        css = (_Path(dj.BASE_DIR) / "static" / "css" / "site.css").read_text(encoding="utf-8")
        self.assertIn(".page-loading", css)
        self.assertIn("prefers-reduced-motion", css)                 # 不喜歡動畫的人不會一直轉
        node = shutil.which("node")
        if node:
            out = subprocess.run([node, str(_Path(dj.BASE_DIR) / "education" / "js_tests" / "loading.test.js")],
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)

    def test_splash_color_is_brand_not_white(self):
        """從主畫面打開時 Android 用 background_color 當啟動畫面，接近白色看起來像當掉"""
        m = self.client.get(reverse("manifest")).json()
        self.assertEqual(m["background_color"], "#0e7c80")
        self.assertEqual(m["theme_color"], "#0e7c80")

    def test_site_name_is_short(self):
        """網站名稱統一叫「血壓小幫手」"""
        html = self.client.get(reverse("education:home")).content.decode()
        self.assertIn("<title>血壓小幫手｜首頁</title>", html)
        self.assertIn('<span class="brand-text">血壓小幫手</span>', html)
        self.assertIn("<h1>血壓小幫手</h1>", html)
        self.assertNotIn("居家量血壓小幫手", html)
        self.assertEqual(self.client.get(reverse("manifest")).json()["name"], "血壓小幫手")

    def test_team_names_only_on_home(self):
        self.assertContains(self.client.get(reverse("education:home")), "陳戎慈")
        self.assertNotContains(self.client.get(reverse("education:topics")), "陳戎慈")


# ---- 題庫出處（組員整理的 6 類 × 5 題） ----
class QuizSourceTests(TestCase):
    def test_every_seeded_question_has_category_and_source(self):
        qs = Question.objects.all()
        self.assertEqual(qs.count(), 30)
        self.assertEqual(sorted(set(qs.values_list("category", flat=True))),
                         sorted(["量測前", "量測姿勢", "量測習慣", "紀錄與判讀", "迷思與照護", "生活習慣"]))
        for cat in set(qs.values_list("category", flat=True)):
            self.assertEqual(qs.filter(category=cat).count(), 5, cat)
        for q in qs:
            self.assertTrue(q.source_title, f"Q{q.order} 沒有來源")
            self.assertTrue(q.source_url or q.source_note, f"Q{q.order} 沒有網址也沒有說明")

    def test_design_suggestions_are_labelled(self):
        for order in (15, 24, 30):
            self.assertIn("設計建議", Question.objects.get(order=order).source_note)

    def test_source_shown_after_answering(self):
        self.client.get(reverse("education:quiz_start"))
        r = self.client.get(reverse("education:quiz_question", args=[1]))
        self.assertContains(r, "不是診斷工具")
        choice = r.context["choices"][0]
        r = self.client.post(reverse("education:quiz_question", args=[1]), {"choice": choice["pk"]}, follow=True)
        q = r.context["question"]
        # 網址裡的 & 在 HTML 會寫成 &amp;（第 19、21、23 題），要用跳脫後的字串比對。
        # 以前直接比對原字串，隨機抽到這 3 題時（約 1/10）測試就會失敗。
        from django.utils.html import escape
        self.assertContains(r, escape(q.source_title))
        if q.source_url:
            self.assertContains(r, f'href="{escape(q.source_url)}"')

    def test_source_url_with_ampersand_is_linked(self):
        """固定測一題網址含 & 的題目，不靠隨機抽到"""
        from django.utils.html import escape
        q = Question.objects.get(order=19)
        self.assertIn("&", q.source_url)
        first = lambda ids, k: [q.pk] + [i for i in ids if i != q.pk][:k - 1]   # 讓第 1 題固定是這題
        with _mock.patch("education.views.random.sample", side_effect=first):
            self.client.get(reverse("education:quiz_start"))
        r = self.client.get(reverse("education:quiz_question", args=[1]))
        choice = r.context["choices"][0]
        r = self.client.post(reverse("education:quiz_question", args=[1]), {"choice": choice["pk"]}, follow=True)
        self.assertEqual(r.context["question"].pk, q.pk)
        self.assertContains(r, f'href="{escape(q.source_url)}"')


class HomeScreenNameTests(TestCase):
    def test_home_screen_name_is_bp_helper(self):
        """加到主畫面時圖示下面的名字：Android 看 manifest，iPhone 看 apple-mobile-web-app-title"""
        manifest = self.client.get(reverse("manifest")).json()
        self.assertEqual(manifest["short_name"], "血壓小幫手")
        self.assertContains(self.client.get("/"), '<meta name="apple-mobile-web-app-title" content="血壓小幫手">')


class OptionNumberTests(TestCase):
    def test_options_are_numbered_not_lettered(self):
        """選項用 1／2／3 編號（長輩不一定熟悉英文字母）"""
        self.client.get(reverse("education:quiz_start"))
        r = self.client.get(reverse("education:quiz_question", args=[1]))
        self.assertEqual([c["no"] for c in r.context["choices"]], ["1", "2", "3"])
        self.assertContains(r, '<span class="lbl">1</span>')
        self.assertNotContains(r, '<span class="lbl">A</span>')


# ---- 上傳圖片自動縮小（education/images.py） ----
def big_photo_file(name="photo.jpg", size=(4000, 3000)):
    """模擬手機拍的大照片，含 EXIF（拍攝地點欄位用 GPSInfo 標記）"""
    from PIL import Image
    img = Image.new("RGB", size, (200, 120, 80))
    exif = img.getexif()
    exif[0x0110] = "Test Phone"          # 相機型號
    exif[0x8825] = {1: "N", 2: (25.0, 2.0, 30.0)}   # GPS
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=95, exif=exif)
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ImageShrinkTests(TestCase):
    def test_uploaded_photo_is_resized_to_webp_without_exif(self):
        from PIL import Image
        from .models import StepImage
        original = big_photo_file()
        img = StepImage.objects.create(topic_slug="posture", step=2, image=original)
        self.assertTrue(img.image.name.endswith(".webp"))
        with Image.open(img.image.path) as im:
            self.assertEqual(max(im.size), 1200)
            self.assertEqual(im.size, (1200, 900))          # 比例不變
            self.assertEqual(len(im.getexif()), 0)          # EXIF（含 GPS）去掉了
        self.assertLess(img.image.size, original.size / 5)

    def test_small_image_is_not_enlarged(self):
        from PIL import Image
        q = Question.objects.order_by("order").first()
        q.image = png_file()
        q.save()
        with Image.open(q.image.path) as im:
            self.assertEqual(im.size, (20, 10))

    def test_resaving_does_not_reprocess(self):
        from .models import StepImage
        img = StepImage.objects.create(topic_slug="722", step=2, image=big_photo_file())
        name = img.image.name
        img.alt = "改說明"
        img.save()
        self.assertEqual(img.image.name, name)

    def test_media_is_cacheable(self):
        from .models import StepImage
        img = StepImage.objects.create(topic_slug="steps", step=2, image=png_file())
        r = self.client.get(img.image.url)
        self.assertEqual(r.status_code, 200)
        self.assertIn("max-age=2592000", r["Cache-Control"])

    def test_shrink_images_command_handles_old_uploads(self):
        from django.core.files.base import ContentFile
        from .models import StepImage
        # 模擬「這個功能做出來之前」就上傳的大圖：直接寫入，不經過縮圖
        raw = big_photo_file("old.jpg").read()
        img = StepImage(topic_slug="record", step=1)
        img.image.save("old.jpg", ContentFile(raw), save=False)
        StepImage.objects.bulk_create([img])
        old = StepImage.objects.get(topic_slug="record")
        old_path = old.image.path
        out = _StringIO()
        _call("shrink_images", stdout=out)
        new = StepImage.objects.get(pk=old.pk)
        self.assertTrue(new.image.name.endswith(".webp"))
        self.assertFalse(_Path(old_path).exists())          # 原本的大檔刪掉了
        self.assertIn("完成 1 張", out.getvalue())
        out = _StringIO()
        _call("shrink_images", stdout=out)                  # 再跑一次不會重複處理
        self.assertIn("已經是縮好的", out.getvalue())
