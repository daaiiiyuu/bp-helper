"""
拍照辨識血壓：把血壓計螢幕的照片交給 AI 影像辨識（Gemini 或 Claude），讀出收縮壓、舒張壓、心跳。
用哪一家由 settings.VISION_PROVIDER 決定（看 .env 填了哪個 Key）。

資料流：
  手機拍照 → 瀏覽器先縮小成 JPEG → POST /records/recognize/
  → recognize_photo（views.py）→ 本檔 recognize()
     1. prepare_image：用 Pillow 確認真的是圖片、轉正方向、縮小、重新存成 JPEG（順便去掉 GPS 等 EXIF 資訊）
     2. call_gemini／call_claude：呼叫 AI（只用 Python 內建的 urllib，不另外裝套件）
     3. parse_reading：從回覆中取出 JSON，檢查數字是否合理
  → 回傳 JSON 給前端填進欄位，使用者核對後才儲存

設計原則：
  - 辨識結果只是「幫忙填欄位」，一定要使用者自己對照血壓計確認後才存檔，不會自動儲存
  - 照片不保存在伺服器上（只在記憶體中處理）
  - 看不清楚就回報失敗、請使用者手動輸入，不讓 AI 用猜的
"""
import base64
import io
import json
import logging
import re
import time
import urllib.error
import urllib.request

from PIL import Image, ImageOps, UnidentifiedImageError

from .forms import LABELS, RANGES

CLAUDE_URL = "https://api.anthropic.com/v1/messages"
CLAUDE_VERSION = "2023-06-01"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
log = logging.getLogger(__name__)  # 失敗原因寫進紀錄（不含照片與 API Key）
MAX_SIDE = 1600          # 縮小到最長邊 1600 px：夠看清楚數字，上傳也快
TIMEOUT_SECONDS = 30

PROMPT = """這是一張家用電子血壓計螢幕的照片。請讀出螢幕上顯示的三個數字。

一般血壓計的排列：
- 收縮壓 systolic：通常標示 SYS，在最上面，是最大的數字
- 舒張壓 diastolic：通常標示 DIA，在中間
- 心跳 pulse：通常標示 PUL 或心形圖示，在最下面

只回傳一個 JSON，不要有其他文字：
{"found": true, "systolic": 整數, "diastolic": 整數, "pulse": 整數, "reason": ""}

如果照片不是血壓計、太模糊、反光看不清楚，或任何一個數字無法確定，不要猜，請回傳：
{"found": false, "systolic": null, "diastolic": null, "pulse": null, "reason": "用一句繁體中文說明原因"}"""


class VisionError(Exception):
    """可以直接顯示給使用者看的錯誤訊息"""


def prepare_image(data):
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError):
        raise VisionError("這不是可以辨識的圖片，請重新拍一張")
    img = ImageOps.exif_transpose(img)  # 手機照片常常是橫的，依 EXIF 轉正
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85)  # 重新存檔時不帶 EXIF（拍攝地點等資訊會被去掉）
    return out.getvalue()


def _post_json(url, body, headers):
    """送出 JSON、取回 JSON；把各種連線錯誤轉成使用者看得懂的訊息"""
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={**headers, "content-type": "application/json"})
    started = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")[:300].replace("\n", " ")
        except Exception:
            detail = ""
        log.warning("拍照辨識失敗：HTTP %s %s", e.code, detail)
        if e.code in (401, 403):
            raise VisionError("辨識服務的 API Key 無效，請聯絡網站管理者；現在請先手動輸入")
        if e.code == 429:
            raise VisionError("辨識服務的免費額度暫時用完或太忙，請稍後再試，或先手動輸入")
        raise VisionError(f"辨識服務發生錯誤（{e.code}），請先手動輸入")
    except (urllib.error.URLError, TimeoutError) as e:
        log.warning("拍照辨識失敗：%s，等了 %.1f 秒（上限 %s 秒）",
                    type(e).__name__, time.monotonic() - started, TIMEOUT_SECONDS)
        raise VisionError("連不到辨識服務，請確認網路，或先手動輸入")


def call_claude(jpeg_bytes, api_key, model):
    body = {
        "model": model,
        "max_tokens": 200,
        "messages": [{
            "role": "user",
            "content": [
                # 官方文件建議：圖片放在文字前面
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                             "data": base64.b64encode(jpeg_bytes).decode("ascii")}},
                {"type": "text", "text": PROMPT},
            ],
        }],
    }
    payload = _post_json(CLAUDE_URL, body, {"x-api-key": api_key, "anthropic-version": CLAUDE_VERSION})
    return "".join(b.get("text", "") for b in payload.get("content", []) if b.get("type") == "text")


def call_gemini(jpeg_bytes, api_key, model):
    body = {
        "contents": [{
            "parts": [
                {"inline_data": {"mime_type": "image/jpeg",
                                 "data": base64.b64encode(jpeg_bytes).decode("ascii")}},
                {"text": PROMPT},
            ],
        }],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
    }
    payload = _post_json(GEMINI_URL.format(model=model), body, {"x-goog-api-key": api_key})
    candidates = payload.get("candidates") or []
    if not candidates:
        raise VisionError("辨識服務沒有回傳結果，請重新拍一張，或手動輸入")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts)


PROVIDERS = {"claude": call_claude, "gemini": call_gemini}


def parse_reading(text):
    """從模型回覆取出 JSON，並用跟手動輸入一樣的規則檢查數字"""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise VisionError("沒有辨識出數字，請重新拍一張，或手動輸入")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        raise VisionError("沒有辨識出數字，請重新拍一張，或手動輸入")

    if not data.get("found"):
        reason = str(data.get("reason") or "").strip()[:60]
        raise VisionError(f"看不清楚螢幕上的數字{('：' + reason) if reason else ''}。請重新拍一張，或手動輸入")

    result = {}
    for key in ("systolic", "diastolic", "pulse"):
        value = data.get(key)
        try:
            value = int(value)
        except (TypeError, ValueError):
            raise VisionError(f"沒有讀到{LABELS[key]}，請重新拍一張，或手動輸入")
        lo, hi = RANGES[key]
        if not lo <= value <= hi:
            raise VisionError(f"讀到的{LABELS[key]}（{value}）不太合理，請重新拍一張，或手動輸入")
        result[key] = value
    if result["systolic"] <= result["diastolic"]:
        raise VisionError("讀到的收縮壓沒有比舒張壓大，可能讀錯了，請重新拍一張，或手動輸入")
    return result


def recognize(data, api_key, model, provider="gemini"):
    call = PROVIDERS.get(provider)
    if call is None:
        raise VisionError("辨識服務設定錯誤，請先手動輸入")
    return parse_reading(call(prepare_image(data), api_key, model))
