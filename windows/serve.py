"""
血壓小幫手：Windows 正式上線用的啟動程式（由工作排程器 BPHelper 開機自動執行，也可手動執行）
- DEBUG=0 安全模式，用 waitress 跑（Windows 不能用 gunicorn；runserver 是開發用的）
- 靜態檔（CSS／JS／語音）由 WhiteNoise 提供；上傳的圖片由專案原本的 SERVE_MEDIA 提供
- 只聽 127.0.0.1，外面的人只能透過 Tailscale Funnel 的 https 網址連進來
- 所有輸出寫到 .demo/server.log（.demo 已在 .gitignore）：開機自動執行時沒有視窗可以看
需要的套件：windows/requirements.txt（update_windows.bat 會自動安裝）
"""
import logging
import os
import secrets
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent      # 專案根目錄（本檔在 windows/ 底下）
os.chdir(BASE)
sys.path.insert(0, str(BASE))

# ---- 1. 輸出寫進 log 檔 ----
LOG_DIR = BASE / ".demo"
LOG_DIR.mkdir(exist_ok=True)
log = open(LOG_DIR / "server.log", "a", encoding="utf-8", buffering=1)
sys.stdout = sys.stderr = log
logging.basicConfig(stream=log, level=logging.INFO,
                    format="%(asctime)s %(name)s %(levelname)s %(message)s")

# ---- 2. 先讀 .env（.env 的設定優先），再補上「上線」的預設值 ----
env_file = BASE / ".env"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

# SECRET_KEY：.env 裡沒有就產生一把寫進去（用來簽登入 Cookie，不能公開）
if not os.environ.get("DJANGO_SECRET_KEY"):
    key = secrets.token_urlsafe(50)
    with open(env_file, "a", encoding="utf-8") as f:
        f.write(f"\n# serve.py 自動產生（上線用金鑰，不要公開）\nDJANGO_SECRET_KEY={key}\n")
    os.environ["DJANGO_SECRET_KEY"] = key

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_DEBUG", "0")                                      # 安全模式
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,.ts.net")    # .ts.net = Tailscale 固定網址
os.environ.setdefault("DJANGO_CSRF_TRUSTED_ORIGINS", "https://*.ts.net")
os.environ.setdefault("DJANGO_SSL_REDIRECT", "0")    # Funnel 本來就是 https，不用再轉址
os.environ.setdefault("DJANGO_SERVE_MEDIA", "1")     # 後台上傳的衛教圖片也由 Django 提供

# ---- 3. 更新資料庫、收集靜態檔 ----
import django  # noqa: E402

django.setup()
from django.core.management import call_command  # noqa: E402

call_command("migrate", interactive=False, verbosity=0)
call_command("collectstatic", interactive=False, verbosity=0)

# ---- 4. 啟動 ----
from django.conf import settings  # noqa: E402
from django.core.wsgi import get_wsgi_application  # noqa: E402
from waitress import serve  # noqa: E402
from whitenoise import WhiteNoise  # noqa: E402

app = WhiteNoise(get_wsgi_application(), root=settings.STATIC_ROOT, prefix=settings.STATIC_URL)
PORT = int(os.environ.get("PORT", "8000"))
logging.info("血壓小幫手啟動：http://127.0.0.1:%s/（專案：%s）", PORT, BASE)
serve(app, host="127.0.0.1", port=PORT, threads=8)
