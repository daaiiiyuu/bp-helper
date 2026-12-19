"""
居家血壓量測衛教與紀錄系統 — Django 設定檔

開發時直接 `python manage.py runserver` 即可；
部署上線時用環境變數覆蓋 SECRET_KEY / DEBUG / ALLOWED_HOSTS（見 README）。
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path):
    """
    讀取專案根目錄的 .env（KEY=VALUE 一行一個），放進環境變數。
    .env 放 API Key 這類不能公開的設定，已寫在 .gitignore，不會進 GitHub。
    範本見 .env.example。已經在環境變數設定的值優先，不會被覆蓋。
    """
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")

# ---- 安全性相關：上線時務必用環境變數覆蓋 ----
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-key-change-me-before-deploy",
)
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]
# 上線（DEBUG=0）卻還在用預設金鑰 → 直接報錯，避免把不安全的設定推上線
if not DEBUG and SECRET_KEY.startswith("dev-only-"):
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured("上線前請設定環境變數 DJANGO_SECRET_KEY")

# 例如部署到 PythonAnywhere：DJANGO_CSRF_TRUSTED_ORIGINS=https://xxx.pythonanywhere.com
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if o.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # 本專案的三個 app
    "education",  # 衛教主題、Quiz、量測前檢查清單
    "records",    # 血壓紀錄（新增、查詢、趨勢圖、CSV）
    "accounts",   # 註冊／登入
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],  # 共用版型 base.html 放這裡
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "education.context_processors.nav",  # 底部導覽列亮哪一格
                "education.context_processors.static_version",  # CSS 版本號，避免舊快取
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---- 資料庫：SQLite（提案第 08 頁）----
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        # 上台時全班同時操作：SQLite 同一時間只能有一個人寫入，其他人要排隊。
        # 實測 60 人同時註冊會出現「database is locked」，以下設定讓大家改成排隊等候，而不是直接出錯：
        #   timeout：最多等 20 秒；IMMEDIATE：交易一開始就排隊，等到 timeout 才報錯
        #     → Django 官方文件「Databases → SQLite notes」對 database is locked 的建議
        #   WAL：寫入時其他人仍可以讀 → SQLite 官方文件 https://www.sqlite.org/wal.html
        "OPTIONS": {
            "transaction_mode": "IMMEDIATE",
            "timeout": 20,
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
        },
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 6}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

# ---- 語系與時區：繁體中文、台北時間 ----
LANGUAGE_CODE = "zh-hant"
TIME_ZONE = "Asia/Taipei"
USE_I18N = True
USE_TZ = True

# ---- 靜態檔 ----
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # 部署時 collectstatic 的輸出位置

# ---- 拍照辨識血壓（AI 影像辨識，可用 Gemini 或 Claude）----
# .env 填了哪一家的 Key 就用哪一家；兩個都填時用 VISION_PROVIDER 指定（預設優先用 Gemini，因為有免費方案）
# 都沒填時，拍照辨識按鈕會顯示「尚未設定」，手動輸入不受影響
_GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
_CLAUDE_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
VISION_PROVIDER = os.environ.get("VISION_PROVIDER") or ("gemini" if _GEMINI_KEY else "claude" if _CLAUDE_KEY else "")
VISION_API_KEY = {"gemini": _GEMINI_KEY, "claude": _CLAUDE_KEY}.get(VISION_PROVIDER, "")
# Gemini 預設用 Flash-Lite：2026-12-19 在 Mac 上實測同一個簡單請求，gemini-3.5-flash 要 58.6 秒、
# gemini-3.8-flash 要 29.6 秒（都會先「思考」），gemini-3.5-flash-lite 只要 0.9 秒。
# 網站最多等 30 秒（records/vision.py 的 TIMEOUT_SECONDS），Flash 太慢會讓辨識一直失敗。
VISION_MODEL = os.environ.get("VISION_MODEL") or {"gemini": "gemini-3.5-flash-lite", "claude": "claude-haiku-5-5"}.get(VISION_PROVIDER, "")
VISION_DAILY_LIMIT = int(os.environ.get("VISION_DAILY_LIMIT", "30"))  # 每個帳號每天最多辨識幾次（控制費用與免費額度）

# ---- AI 預錄語音（python manage.py generate_speech 用；網站播放時不需要 Key）----
GEMINI_API_KEY = _GEMINI_KEY
# 原本的 gemini-3.1-flash-tts-preview 已於 2026-11-17 停用，Google 建議改用 gemini-3.8-flash-tts
# （https://ai.google.dev/gemini-api/docs/deprecations）。只影響重新產生語音，已產生的語音檔不受影響。
SPEECH_MODEL = os.environ.get("SPEECH_MODEL", "gemini-3.8-flash-tts")

# ---- 使用者上傳的檔案（後台上傳的衛教圖片、題目圖片）----
# 跟 db.sqlite3 一樣是「網站資料」，存在這台電腦上，不會進 GitHub（見 .gitignore）
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
# 後台上傳的圖片要不要由 Django 自己提供：開發模式一定會；
# 用 demo.sh 上台展示（DEBUG=0）時也要開，否則衛教圖片會破圖。正式主機改由主機設定提供
SERVE_MEDIA = DEBUG or os.environ.get("DJANGO_SERVE_MEDIA", "0") == "1"
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024  # 比圖片上限 5 MB 稍大，留給表單其他欄位

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- 登入相關導向 ----
# ---- 上線時的安全設定（只在 DEBUG=0 時啟用，本機開發不受影響）----
if not DEBUG:
    SESSION_COOKIE_SECURE = True      # Cookie 只透過 HTTPS 傳送
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # PythonAnywhere / Render 前面有反向代理
    SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SSL_REDIRECT", "1") == "1"
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_REFERRER_POLICY = "same-origin"

# 關掉 DEBUG 後，網站出錯時 Django 預設只會寄信給管理者（我們沒設定），終端機什麼都看不到。
# 這裡改成把錯誤印在終端機（demo.sh 會存進 .demo/django.log），方便現場查原因；觀眾只會看到友善的錯誤頁
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
        # 拍照辨識失敗的原因（Google 回傳的錯誤、逾時）寫到終端機；demo.sh 會存進 .demo/django.log
        "records.vision": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

# 登入維持 90 天：長輩忘記密碼就等於流失（登入頁可取消「記住我」）
SESSION_COOKIE_AGE = 60 * 60 * 24 * 90

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "records:list"
LOGOUT_REDIRECT_URL = "education:home"
