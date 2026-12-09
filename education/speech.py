"""
AI 預錄語音（Gemini 語音生成）

固定內容（衛教、題目、選項、解說、檢查清單）事先用
    python manage.py generate_speech
產生成 MP3，存在 static/speech/<文字的雜湊>.mp3，會一起進 GitHub。
網頁朗讀時：有預錄檔就播預錄檔；沒有就退回手機內建語音（static/js/speak.js）。

用文字內容的雜湊當檔名：文字一改，雜湊就變，舊的語音不會被誤用；重新執行指令就會補上新的。
"""
import hashlib
from pathlib import Path

from django.conf import settings
from django.templatetags.static import static

SPEECH_DIR = Path(settings.BASE_DIR) / "static" / "speech"

# 固定短句：程式裡會用到的提示語
PHRASES = {
    "correct": "答對了！",
    "wrong_intro": "再複習一下。正確答案是",
    "timer_done": "時間到，可以開始量血壓了",
    "sample": "您好，這是居家量血壓小幫手的朗讀聲音。",
}
# 選項編號：用數字 1、2、3，不用 A、B、C（長輩不一定熟悉英文字母）
NUMBERS = ["1", "2", "3", "4"]


def normalize(text):
    return " ".join(str(text).split())


def clip_key(text):
    return hashlib.sha1(normalize(text).encode("utf-8")).hexdigest()[:16]


def clip_path(text, ext="mp3"):
    return SPEECH_DIR / f"{clip_key(text)}.{ext}"


def clip_url(text):
    """有預錄語音就回傳網址，沒有回傳 None"""
    if not normalize(text):
        return None
    for ext in ("mp3", "wav"):
        if clip_path(text, ext).exists():
            return static(f"speech/{clip_key(text)}.{ext}")
    return None


def playlist(texts):
    """一串文字依序播放；只要有一段沒有預錄語音，就回傳空字串（整段改用手機語音，避免聲音忽然換人）"""
    urls = [clip_url(t) for t in texts if normalize(t)]
    return " ".join(urls) if urls and all(urls) else ""


def all_texts():
    """所有需要預錄的文字（給 generate_speech 指令用）"""
    from .content import CHECKLIST_ITEMS, TOPICS
    from .models import Question

    texts = list(PHRASES.values()) + NUMBERS
    for topic in TOPICS:
        for step in topic["steps"]:
            texts += [step["title"], step["body"]]
    texts += [label for _, label in CHECKLIST_ITEMS]
    for q in Question.objects.prefetch_related("choices"):
        texts += [q.text, q.explanation] + [c.text for c in q.choices.all()]
    seen, unique = set(), []
    for t in texts:
        t = normalize(t)
        if t and t not in seen:
            seen.add(t)
            unique.append(t)
    return unique
