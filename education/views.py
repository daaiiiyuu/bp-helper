"""
education app 的 View：首頁、衛教主題、Quiz、量測前檢查清單、QR Code

學習進度、Quiz 作答都存在 session（瀏覽器的登入狀態），
所以「不用註冊也能學、能測驗」；只有血壓紀錄需要帳號。
"""
import io
import time

import qrcode
import qrcode.image.svg
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .content import SOURCE_722, TOPIC_BY_SLUG, TOPICS, review_topic
from .forms import ChecklistForm
from .models import Question

# 完成檢查清單後，多久之內進到「輸入血壓」會自動帶入已勾選（秒）
CHECKLIST_VALID_SECONDS = 60 * 60


# ------------------------------------------------------------------
# ① 首頁
# ------------------------------------------------------------------
def home(request):
    ctx = {"topics": TOPICS, "quiz_count": Question.objects.count()}
    if request.user.is_authenticated:
        ctx["today"] = _today_summary(request.user)
    return render(request, "education/home.html", ctx)


def _today_summary(user):
    """
    登入後首頁的「今天」卡片：今天早上、晚上量了沒、上次數值、下一步該做什麼
    （延後 import，避免 education 與 records 互相 import）
    """
    from django.utils import timezone

    from records.models import BloodPressureRecord, Challenge722
    from records.progress import compute_progress

    Period = BloodPressureRecord.Period
    now = timezone.localtime()
    today = now.date()
    mine = BloodPressureRecord.objects.filter(user=user)
    todays = list(mine.filter(measured_at__date=today).order_by("measured_at"))
    morning = [r for r in todays if r.period == Period.MORNING]
    evening = [r for r in todays if r.period == Period.EVENING]

    # 下一步：依現在時間與今天完成狀況，決定首頁大按鈕要說什麼
    h = now.hour
    if 4 <= h < 12 and not morning:
        action, hint = "量早上的血壓", "起床後、上完廁所，靜坐 5 分鐘再量"
    elif (h >= 18 or h < 4) and not evening:
        action, hint = "量晚上的血壓", "睡前量，量之前先靜坐 5 分鐘"
    elif morning and evening:
        action, hint = None, "今天早晚都量好了，明天繼續保持！"
    elif not evening:
        action, hint = None, "晚上睡前記得再量一次"
    else:
        action, hint = None, "明天起床後記得量"

    ch = Challenge722.objects.filter(user=user).first()
    active = ch if ch and not ch.is_finished(today) else None
    return {
        "date": today,
        "weekday": "一二三四五六日"[today.weekday()],
        "morning": morning[-1] if morning else None,
        "evening": evening[-1] if evening else None,
        "last": mine.first(),  # ordering = -measured_at
        "action": action,
        "hint": hint,
        "challenge": active,
        "progress": compute_progress(user, active.start_date) if active else None,
        "has_any": mine.exists(),
    }


# ------------------------------------------------------------------
# ② 選擇主題（看過的主題會打勾）
# ------------------------------------------------------------------
def topic_list(request):
    done = set(request.session.get("topics_done", []))
    topics = [{**t, "done": t["slug"] in done} for t in TOPICS]
    return render(request, "education/topic_list.html", {
        "topics": topics,
        "done_count": len(done & set(TOPIC_BY_SLUG)),
        "total": len(TOPICS),
        "quiz_count": Question.objects.count(),
    })


# ------------------------------------------------------------------
# ③ 圖文學習：一頁一步驟，圖片 + 短句
# ------------------------------------------------------------------
def topic_step(request, slug, step=1):
    topic = TOPIC_BY_SLUG.get(slug)
    if topic is None:
        raise Http404("找不到這個衛教主題")
    steps = topic["steps"]
    if not 1 <= step <= len(steps):
        raise Http404("沒有這一頁")

    is_last = step == len(steps)
    if is_last:
        # 讀到最後一頁就算看過，在主題列表打勾
        done = set(request.session.get("topics_done", []))
        done.add(slug)
        request.session["topics_done"] = sorted(done)

    idx = [t["slug"] for t in TOPICS].index(slug)
    next_topic = TOPICS[idx + 1] if idx + 1 < len(TOPICS) else None

    return render(request, "education/topic_step.html", {
        "topic": topic,
        "item": steps[step - 1],
        "step": step,
        "total": len(steps),
        "progress": round(step / len(steps) * 100),
        "prev_step": step - 1 if step > 1 else None,
        "next_step": step + 1 if not is_last else None,
        "is_last": is_last,
        "next_topic": next_topic,
        "source": SOURCE_722,
    })


# ------------------------------------------------------------------
# ④ Quiz：每題作答後立即回饋，答錯給解說與「返回重新複習」
# session["quiz"] = {"answers": {"1": "B", ...}}
# ------------------------------------------------------------------
def quiz_start(request):
    request.session["quiz"] = {"answers": {}}
    first = Question.objects.order_by("order").first()
    if first is None:
        return render(request, "education/quiz_empty.html")
    return redirect("education:quiz_question", order=first.order)


def quiz_question(request, order):
    question = get_object_or_404(Question.objects.prefetch_related("choices"), order=order)
    questions = list(Question.objects.order_by("order").values_list("order", flat=True))
    position = questions.index(order) + 1
    next_order = questions[position] if position < len(questions) else None

    quiz = request.session.get("quiz", {"answers": {}})
    selected = None
    is_correct = None

    if request.method == "POST":
        label = request.POST.get("choice", "")
        choice = question.choices.filter(label=label).first()
        if choice is not None:
            selected = choice.label
            is_correct = choice.is_correct
            quiz["answers"][str(order)] = {"label": selected, "correct": is_correct}
            request.session["quiz"] = quiz
    elif str(order) in quiz["answers"]:
        # 重新整理頁面時，保留剛剛的作答結果
        prev = quiz["answers"][str(order)]
        selected, is_correct = prev["label"], prev["correct"]

    topic = review_topic(question.topic_slug)
    return render(request, "education/quiz_question.html", {
        "question": question,
        "choices": question.choices.all(),
        "position": position,
        "total": len(questions),
        "progress": round(position / len(questions) * 100),
        "selected": selected,
        "answered": selected is not None,
        "is_correct": is_correct,
        "correct_choice": question.correct_choice,
        "next_order": next_order,
        "review_url": reverse("education:topic", args=[topic["slug"]]) if topic else None,
        "review_title": topic["title"] if topic else None,
    })


def quiz_result(request):
    answers = request.session.get("quiz", {}).get("answers", {})
    questions = Question.objects.order_by("order").prefetch_related("choices")
    rows = []
    for q in questions:
        a = answers.get(str(q.order))
        topic = review_topic(q.topic_slug)
        rows.append({
            "question": q,
            "answered": a is not None,
            "label": a["label"] if a else None,
            "correct": a["correct"] if a else False,
            "correct_choice": q.correct_choice,
            "topic": topic,
        })
    score = sum(1 for r in rows if r["correct"])
    return render(request, "education/quiz_result.html", {
        "rows": rows,
        "score": score,
        "total": len(rows),
        "all_correct": score == len(rows) and len(rows) > 0,
    })


# ------------------------------------------------------------------
# 量測前檢查清單：全部勾完才算完成，接著可以直接去輸入血壓
# ------------------------------------------------------------------
def checklist(request):
    if request.method == "POST":
        form = ChecklistForm(request.POST)
        if form.is_valid():
            request.session["checklist_ok_at"] = time.time()
            return render(request, "education/checklist_done.html")
    else:
        form = ChecklistForm()
    return render(request, "education/checklist.html", {"form": form, "source": SOURCE_722})


def checklist_recently_done(request):
    """給 records app 用：一小時內是否完成過檢查清單"""
    ts = request.session.get("checklist_ok_at")
    return ts is not None and time.time() - ts < CHECKLIST_VALID_SECONDS


# ------------------------------------------------------------------
# 手機掃碼即可開啟：門診時衛教人員給民眾掃這個 QR Code
# ------------------------------------------------------------------
def qr_code(request):
    site_url = request.build_absolute_uri(reverse("education:home"))
    img = qrcode.make(site_url, image_factory=qrcode.image.svg.SvgPathImage, box_size=12, border=2)
    buf = io.BytesIO()
    img.save(buf)
    svg = buf.getvalue().decode("utf-8")
    # 去掉 XML 宣告，才能直接嵌進 HTML
    svg = svg[svg.find("<svg"):]
    return render(request, "education/qr.html", {"svg": svg, "site_url": site_url})
