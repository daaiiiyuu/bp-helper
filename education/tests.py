from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .content import TOPICS
from .models import Question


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

    def test_quiz_flow_scoring(self):
        q1 = Question.objects.get(order=1)
        q2 = Question.objects.get(order=2)

        correct_choice = q1.choices.get(is_correct=True)
        wrong_choice = (
            q2.choices.filter(is_correct=False)
            .order_by("label")
            .first()
        )
        self.assertIsNotNone(wrong_choice)

        r = self.client.get(reverse("education:quiz_start"))
        self.assertRedirects(
            r,
            reverse("education:quiz_question", args=[1]),
        )

        # 第一題答對：從資料庫取得正確選項。
        r = self.client.post(
            reverse("education:quiz_question", args=[1]),
            {"choice": correct_choice.label},
        )
        self.assertContains(r, "正確")

        # 第二題答錯：不再假設 A 一定是錯誤答案。
        r = self.client.post(
            reverse("education:quiz_question", args=[2]),
            {"choice": wrong_choice.label},
        )
        self.assertContains(r, "再複習一下")
        self.assertContains(r, "返回重新複習")

        r = self.client.get(reverse("education:quiz_result"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["score"], 1)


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
        self.client.get(reverse("education:quiz_start"))
        wrong = q.choices.filter(is_correct=False).first()
        r = self.client.post(reverse("education:quiz_question", args=[q.order]), {"choice": wrong.label})
        self.assertContains(r, "再複習一下")
        self.assertNotContains(r, "返回重新複習")
        self.assertEqual(self.client.get(reverse("education:home")).context["quiz_count"], len(
            __import__("importlib").import_module("education.migrations.0002_seed_quiz").QUIZ))
