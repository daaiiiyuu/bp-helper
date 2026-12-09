"""
education app 的 View：首頁、衛教主題、Quiz、量測前檢查清單、QR Code

學習進度、Quiz 作答都存在 session（瀏覽器的登入狀態），
所以「不用註冊也能學、能測驗」；只有血壓紀錄需要帳號。
"""
import io
import random
import time

import qrcode
import qrcode.image.svg
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .content import CHECKLIST_ITEMS, SOURCE_722, TOPIC_BY_SLUG, TOPICS, review_topic
from .speech import PHRASES, playlist
from .forms import ChecklistForm
from .models import Choice, Question, StepImage

# 完成檢查清單後，多久之內進到「輸入血壓」會自動帶入已勾選（秒）
CHECKLIST_VALID_SECONDS = 60 * 60


# ------------------------------------------------------------------
# ① 首頁
# ------------------------------------------------------------------
def home(request):
    ctx = {"topics": TOPICS, "quiz_count": Question.objects.count(), "quiz_per_round": QUIZ_PER_ROUND}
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
        "quiz_per_round": QUIZ_PER_ROUND,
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
        # 後台有上傳圖片就用圖片，沒有就用原本的 SVG 示意圖
        "uploaded": StepImage.objects.filter(topic_slug=slug, step=step).first(),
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
# 每次測驗從題庫隨機抽幾題
QUIZ_PER_ROUND = 5
# 選項編號用數字（長輩不一定熟悉英文字母 A／B／C）
NUMBERS = "12345678"


def quiz_start(request):
    """
    開始一次新的測驗：從題庫隨機抽 QUIZ_PER_ROUND 題，每題的選項順序也打亂。
    抽到的題目和選項順序存在 session，作答期間重新整理不會變；按「重新測驗」才重抽。

    session["quiz"] = {
        "questions": [{"id": 題目 pk, "choices": [打亂後的選項 pk, ...]}, ...],
        "answers":   {"1": {"choice": 選項 pk, "correct": True}, ...},   # key 是第幾題（1 起算）
    }
    """
    ids = list(Question.objects.values_list("pk", flat=True))
    if not ids:
        return render(request, "education/quiz_empty.html")
    picked = random.sample(ids, min(QUIZ_PER_ROUND, len(ids)))
    choice_ids = {}
    for qid, cid in Choice.objects.filter(question_id__in=picked).values_list("question_id", "pk"):
        choice_ids.setdefault(qid, []).append(cid)
    round_ = []
    for qid in picked:
        cids = choice_ids.get(qid, [])
        random.shuffle(cids)
        round_.append({"id": qid, "choices": cids})
    request.session["quiz"] = {"questions": round_, "answers": {}}
    return redirect("education:quiz_question", n=1)


def _current_round(request):
    """取出目前這次測驗；沒有（或是舊版格式）就回傳 None"""
    quiz = request.session.get("quiz")
    if not isinstance(quiz, dict) or not quiz.get("questions"):
        return None
    return quiz


def _display_choices(question, choice_order):
    """
    依這次測驗打亂後的順序排列選項，並依「畫面上的位置」重新編號 1／2／3。
    （資料庫裡的 label 只是原始順序，畫面上不用它。）
    """
    by_id = {c.pk: c for c in question.choices.all()}
    ordered = [by_id[cid] for cid in choice_order if cid in by_id]
    ordered += [c for c in by_id.values() if c.pk not in choice_order]  # 後台新增的選項放最後
    return [{"pk": c.pk, "no": NUMBERS[i], "text": c.text, "is_correct": c.is_correct}
            for i, c in enumerate(ordered)]


def quiz_question(request, n):
    quiz = _current_round(request)
    if quiz is None or not 1 <= n <= len(quiz["questions"]):
        return redirect("education:quiz_start")  # 直接打網址或測驗已過期：重新開始

    item = quiz["questions"][n - 1]
    question = get_object_or_404(Question.objects.prefetch_related("choices"), pk=item["id"])
    choices = _display_choices(question, item["choices"])
    total = len(quiz["questions"])

    if request.method == "POST":
        try:
            picked = int(request.POST.get("choice", ""))
        except ValueError:
            picked = None
        chosen = next((c for c in choices if c["pk"] == picked), None)  # 只接受這一題的選項
        if chosen is not None:
            quiz["answers"][str(n)] = {"choice": chosen["pk"], "correct": chosen["is_correct"]}
            request.session["quiz"] = quiz

    answer = quiz["answers"].get(str(n))  # 重新整理頁面時保留剛剛的作答結果
    topic = review_topic(question.topic_slug)
    correct = next((c for c in choices if c["is_correct"]), None)
    # AI 預錄語音：題目 →「A」→ 選項 →「B」→ 選項…（依這次打亂後的順序接起來）
    question_audio = playlist([question.text] + [t for c in choices for t in (c["no"], c["text"])])
    if answer and answer["correct"]:
        feedback_texts = [PHRASES["correct"], question.explanation]
    elif answer and correct:
        feedback_texts = [PHRASES["wrong_intro"], correct["no"], correct["text"], question.explanation]
    else:
        feedback_texts = []
    return render(request, "education/quiz_question.html", {
        "question_audio": question_audio,
        "feedback_speech": "。".join(feedback_texts),
        "feedback_audio": playlist(feedback_texts),
        "question": question,
        "choices": choices,
        "choices_speech": "".join(f"{c['no']}，{c['text']}。" for c in choices),
        # 朗讀用：題目（結尾已有標點就不再加句號）＋選項
        "question_speech": question.text + ("" if question.text.endswith(("？", "?", "。", "！")) else "。")
                           + "".join(f"{c['no']}，{c['text']}。" for c in choices),
        "position": n,
        "total": total,
        "progress": round(n / total * 100),
        "answered": answer is not None,
        "selected": answer["choice"] if answer else None,
        "is_correct": answer["correct"] if answer else None,
        "correct_choice": next((c for c in choices if c["is_correct"]), None),
        "next_n": n + 1 if n < total else None,
        "review_url": reverse("education:topic", args=[topic["slug"]]) if topic else None,
        "review_title": topic["title"] if topic else None,
    })


def quiz_result(request):
    quiz = _current_round(request)
    if quiz is None:
        return redirect("education:quiz_start")
    questions = Question.objects.in_bulk([item["id"] for item in quiz["questions"]])
    rows = []
    for n, item in enumerate(quiz["questions"], start=1):
        q = questions.get(item["id"])
        if q is None:  # 題目在作答期間被後台刪掉
            continue
        choices = _display_choices(q, item["choices"])
        a = quiz["answers"].get(str(n))
        picked = next((c for c in choices if a and c["pk"] == a["choice"]), None)
        rows.append({
            "question": q,
            "answered": a is not None,
            "picked": picked,
            "correct": bool(a and a["correct"]),
            "correct_choice": next((c for c in choices if c["is_correct"]), None),
            "topic": review_topic(q.topic_slug),
        })
    score = sum(1 for r in rows if r["correct"])
    return render(request, "education/quiz_result.html", {
        "rows": rows,
        "score": score,
        "total": len(rows),
        "all_correct": score == len(rows) and len(rows) > 0,
        "bank_size": Question.objects.count(),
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
    return render(request, "education/checklist.html", {
        "form": form, "source": SOURCE_722,
        "checklist_audio": playlist([label for _, label in CHECKLIST_ITEMS]),
    })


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
