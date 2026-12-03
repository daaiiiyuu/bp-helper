"""
把固定內容（衛教、題目、選項、解說、檢查清單、提示語）預錄成 MP3，存在 static/speech/

兩種聲音來源（--engine）：
  gemini（預設）— Google Gemini 語音生成，需要 .env 的 GEMINI_API_KEY；免費方案有次數限制
  macos          — Mac 內建的語音（say 指令），不用 Key、沒有次數限制、離線就能產生；
                   建議先到「系統設定 → 輔助使用 → 朗讀內容 → 系統聲音 → 管理聲音」
                   下載中文（台灣）的「美佳（優化）」或「高品質」版本，聲音會自然很多

    python manage.py generate_speech --dry-run            # 只列出還缺幾段
    python manage.py generate_speech                      # 用 Gemini 產生還沒有的語音
    python manage.py generate_speech --engine macos       # 改用 Mac 內建語音
    python manage.py generate_speech --list-voices        # 列出 Mac 上可用的中文語音
    python manage.py generate_speech --prune              # 刪掉內容已經不用的舊語音檔

已經產生過的會跳過，可以隨時中斷、之後繼續。
同一段朗讀最好用同一種聲音：換 engine 或換聲音前，先清空 static/speech/ 裡的 .mp3。
"""
import base64
import io
import json
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from education.speech import SPEECH_DIR, all_texts, clip_key, clip_path

INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
GENERATE_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_STYLE = ("warm, clear and slightly slow, like a friendly nurse explaining to an elderly patient "
                 "in Taiwanese Mandarin")


# ----------------------------------------------------------------------
# Gemini
# ----------------------------------------------------------------------
class Quota(Exception):
    """額度用完。per_day＝是不是「每天」的額度；retry＝建議等幾秒；limit＝額度上限（看得到的話）"""

    def __init__(self, per_day, retry, limit, raw):
        super().__init__(raw)
        self.per_day, self.retry, self.limit = per_day, retry, limit


def _parse_quota(body):
    """從 Gemini 的 429 錯誤內容找出：每分鐘還是每天的額度、上限幾次、建議等多久"""
    per_day, retry, limit = False, None, None
    try:
        details = json.loads(body).get("error", {}).get("details", [])
    except (ValueError, AttributeError):
        details = []
    for d in details:
        for v in d.get("violations", []):
            qid = (v.get("quotaId") or "") + (v.get("quotaMetric") or "")
            if "PerDay" in qid or "per_day" in qid.lower():
                per_day = True
            if v.get("quotaValue"):
                limit = v["quotaValue"]
        if d.get("retryDelay"):
            m = re.match(r"([\d.]+)s", d["retryDelay"])
            if m:
                retry = float(m.group(1))
    if not details and re.search(r"per ?day", body, re.I):
        per_day = True
    return per_day, retry, limit


def _post(url, body, key):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"x-goog-api-key": key, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:  # 兩種 API 遇到額度用完都走這裡
            raw = e.read().decode("utf-8", "ignore") if e.fp else ""
            raise Quota(*_parse_quota(raw), raw)
        raise


def _pcm_from_wav(data):
    with wave.open(io.BytesIO(data)) as w:
        return w.readframes(w.getnframes()), w.getframerate()


class GeminiEngine:
    """先試新版 Interactions API；不支援這個模型（400/404）就改用 generateContent，並記住哪個能用"""

    def __init__(self, key, model, voice, style):
        self.key, self.model, self.voice, self.style = key, model, voice, style
        self.api = None  # "interactions" 或 "generate"，第一次成功後就固定

    def _interactions(self, text):
        payload = _post(INTERACTIONS_URL, {
            "model": self.model,
            "input": [{"type": "user_input", "content": [{
                "type": "text", "text": text,
                "annotations": [{"type": "speech_metadata", "style": self.style}],
            }]}],
            "response_format": {"type": "audio", "mime_type": "audio/wav"},
            "generation_config": {"speech_config": [{"voice": self.voice}]},
        }, self.key)
        audio = [c for s in payload.get("steps", []) if s.get("type") == "model_output"
                 for c in s.get("content", []) if c.get("type") == "audio"]
        if not audio:
            raise ValueError("回應裡沒有音訊")
        return _pcm_from_wav(base64.b64decode(audio[-1]["data"]))

    def _generate(self, text):
        payload = _post(GENERATE_URL.format(model=self.model), {
            "contents": [{"parts": [{"text": f"Say in a {self.style} voice: {text}"}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voice}}},
            },
        }, self.key)
        parts = payload["candidates"][0]["content"]["parts"]
        inline = next(p.get("inlineData") or p.get("inline_data") for p in parts
                      if p.get("inlineData") or p.get("inline_data"))
        raw = base64.b64decode(inline["data"])
        mime = inline.get("mimeType") or inline.get("mime_type") or ""
        if mime.startswith("audio/wav") or raw[:4] == b"RIFF":
            return _pcm_from_wav(raw)
        rate = int(mime.split("rate=")[1].split(";")[0]) if "rate=" in mime else 24000
        return raw, rate  # 沒有檔頭的 PCM：24 kHz、16-bit、單聲道

    def synthesize(self, text):
        if self.api == "generate":
            return self._generate(text)
        try:
            result = self._interactions(text)
            self.api = "interactions"
            return result
        except urllib.error.HTTPError as e:
            if self.api == "interactions" or e.code not in (400, 404):
                raise
        except ValueError:
            if self.api == "interactions":
                raise
        result = self._generate(text)
        self.api = "generate"
        return result


# ----------------------------------------------------------------------
# Mac 內建語音
# ----------------------------------------------------------------------
def list_mac_voices():
    """回傳 [(聲音名稱, 語言)]，只列中文。say -v '?' 每行格式：名稱（可能有空白） 語言代碼 # 範例句"""
    if not shutil.which("say"):
        return []
    out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout
    return parse_say_voices(out)


def parse_say_voices(output):
    voices = []
    for line in output.splitlines():
        m = re.match(r"^(.+?)\s+([a-z]{2,3}[_-][A-Za-z]{2,4})\s+#", line)
        if m and m.group(2).lower().startswith(("zh", "cmn")):
            voices.append((m.group(1).strip(), m.group(2)))
    return voices


def best_mac_voice(voices):
    """台灣中文優先；名稱有 Premium／Enhanced／優化／高品質 的優先"""
    def score(v):
        name, lang = v
        s = 100 if re.search(r"zh[_-]TW", lang, re.I) else 40
        if re.search(r"premium|高品質", name, re.I):
            s += 30
        elif re.search(r"enhanced|優化|增強", name, re.I):
            s += 20
        return s
    return max(voices, key=score)[0] if voices else None


class MacEngine:
    def __init__(self, voice, rate):
        if not shutil.which("say"):
            raise CommandError("找不到 say 指令：--engine macos 只能在 Mac 上使用")
        voices = list_mac_voices()
        self.voice = voice or best_mac_voice(voices)
        if not self.voice:
            raise CommandError("這台 Mac 沒有中文語音。請到「系統設定 → 輔助使用 → 朗讀內容 → 系統聲音 → 管理聲音」"
                               "下載中文（台灣）的聲音後再試")
        self.rate = rate

    def synthesize(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "clip.wav"
            cmd = ["say", "-v", self.voice, "--file-format=WAVE", "--data-format=LEI16@24000", "-o", str(out)]
            if self.rate:
                cmd += ["-r", str(self.rate)]
            subprocess.run(cmd + [text], check=True, capture_output=True)
            return _pcm_from_wav(out.read_bytes())


# ----------------------------------------------------------------------
def save_clip(text, pcm, rate):
    """存成 MP3（有安裝 lameenc 時）；沒有就存 WAV"""
    try:
        import lameenc
        enc = lameenc.Encoder()
        enc.set_bit_rate(40)          # 語音用 40 kbps 就很清楚，檔案小
        enc.set_in_sample_rate(rate)
        enc.set_channels(1)
        enc.set_quality(2)
        path = clip_path(text, "mp3")
        path.write_bytes(enc.encode(pcm) + enc.flush())
    except ImportError:
        path = clip_path(text, "wav")
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
    return path


class Command(BaseCommand):
    help = "預錄衛教、題目、檢查清單的語音（Gemini 或 Mac 內建語音）"

    def add_arguments(self, parser):
        parser.add_argument("--engine", choices=["gemini", "macos"], default="gemini")
        parser.add_argument("--voice", default="", help="Gemini 預設 Sulafat（溫暖）；Mac 預設自動挑最好的中文聲音")
        parser.add_argument("--model", default=getattr(settings, "SPEECH_MODEL", "gemini-3.1-flash-tts-preview"))
        parser.add_argument("--style", default=DEFAULT_STYLE)
        parser.add_argument("--rate", type=int, default=0, help="Mac 語音的語速（每分鐘字數，不填用系統預設）")
        parser.add_argument("--delay", type=float, default=6.0, help="Gemini 每段之間等幾秒")
        parser.add_argument("--limit", type=int, default=0, help="這次最多產生幾段（0＝全部）")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--prune", action="store_true", help="刪除內容已經不用的語音檔")
        parser.add_argument("--list-voices", action="store_true", help="列出 Mac 上可用的中文語音")

    def handle(self, *args, **o):
        if o["list_voices"]:
            voices = list_mac_voices()
            if not voices:
                self.stdout.write("沒有找到 Mac 中文語音（或不是在 Mac 上執行）")
            for name, lang in voices:
                mark = "  ← 自動會選這個" if name == best_mac_voice(voices) else ""
                self.stdout.write(f"{name}（{lang}）{mark}")
            return

        SPEECH_DIR.mkdir(parents=True, exist_ok=True)
        texts = all_texts()
        missing = [t for t in texts if not (clip_path(t, "mp3").exists() or clip_path(t, "wav").exists())]
        self.stdout.write(f"共 {len(texts)} 段文字，已有 {len(texts) - len(missing)} 段，還缺 {len(missing)} 段")

        if o["prune"]:
            keep = {clip_key(t) for t in texts}
            removed = [p for p in SPEECH_DIR.glob("*.*") if p.suffix in (".mp3", ".wav") and p.stem not in keep]
            for p in removed:
                p.unlink()
            self.stdout.write(f"刪除 {len(removed)} 個不用的語音檔")

        if o["dry_run"] or not missing:
            for t in missing[:10]:
                self.stdout.write(f"  缺：{t[:40]}")
            return
        if o["limit"]:
            missing = missing[:o["limit"]]

        if o["engine"] == "macos":
            engine = MacEngine(o["voice"], o["rate"])
            voice_label, delay = f"Mac：{engine.voice}", 0
        else:
            key = getattr(settings, "GEMINI_API_KEY", "")
            if not key:
                raise CommandError("找不到 GEMINI_API_KEY，請先在 .env 設定；或改用 --engine macos")
            engine = GeminiEngine(key, o["model"], o["voice"] or "Sulafat", o["style"])
            voice_label, delay = f"Gemini：{engine.voice}（{o['model']}）", o["delay"]
        self.stdout.write(f"聲音：{voice_label}")

        done = 0
        for i, text in enumerate(missing, start=1):
            waits = 0
            while True:
                try:
                    pcm, rate = engine.synthesize(text)
                    path = save_clip(text, pcm, rate)
                    done += 1
                    self.stdout.write(f"[{i}/{len(missing)}] ✓ {path.name}（{len(pcm) / rate / 2:.1f} 秒）{text[:24]}")
                    break
                except Quota as q:
                    limit = f"（上限 {q.limit} 次）" if q.limit else ""
                    if q.per_day or waits >= 5:
                        self._write_index(texts, voice_label)
                        kind = "今天的" if q.per_day else ""
                        raise CommandError(
                            f"Gemini {kind}免費額度用完{limit}：這次完成 {done} 段，還缺 {len(missing) - i + 1} 段。\n"
                            f"可以明天再執行同一個指令從這裡繼續；或改用 Mac 內建語音（不限次數）：\n"
                            f"  rm static/speech/*.mp3 && python manage.py generate_speech --engine macos\n"
                            f"目前額度可以在 https://ai.dev/rate-limit 查看")
                    wait = (q.retry or 60) + 2
                    waits += 1
                    self.stdout.write(f"  每分鐘的額度用完{limit}，等 {wait:.0f} 秒再試…")
                    time.sleep(wait)
                except urllib.error.HTTPError as e:
                    detail = e.read().decode("utf-8", "ignore")[:300] if e.fp else ""
                    raise CommandError(f"Gemini 回傳錯誤 {e.code}：{detail}\n"
                                       f"若是模型名稱的問題，可以用 --model 換一個，例如 gemini-2.5-flash-preview-tts")
                except urllib.error.URLError:
                    raise CommandError("連不到 Gemini，請確認網路")
                except subprocess.CalledProcessError as e:
                    raise CommandError(f"Mac 語音產生失敗：{e.stderr.decode('utf-8', 'ignore')[:200]}")
            if delay:
                time.sleep(delay)

        self._write_index(texts, voice_label)
        self.stdout.write(self.style.SUCCESS(f"完成 {done} 段語音，存在 static/speech/"))

    def _write_index(self, texts, voice_label):
        """記錄每個檔案對應的文字與聲音（方便檢查，網站本身不需要這個檔）"""
        index = {clip_key(t): t for t in texts if clip_path(t, "mp3").exists() or clip_path(t, "wav").exists()}
        (SPEECH_DIR / "index.json").write_text(json.dumps(
            {"voice": voice_label, "clips": index}, ensure_ascii=False, indent=1), encoding="utf-8")
