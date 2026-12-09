#!/bin/bash
# ============================================================
#  一鍵開網站給大家用（上台 Demo 用）
#
#  做的事：
#    1. 用「安全模式」（DEBUG=0）啟動 Django —— 出錯時觀眾只會看到友善的錯誤頁，
#       不會看到程式碼、檔案路徑等技術細節
#    2. 開 Cloudflare Tunnel，產生一個 https 網址，任何網路的手機都能開
#    3. 在終端機印出網址與 QR Code，並在瀏覽器打開 QR Code 頁（可投影給台下掃）
#
#  用法：  cd ~/Downloads/bp_helper && ./demo.sh
#  關閉：  在這個終端機按 Ctrl+C（Django 和 Tunnel 會一起關掉）
#
#  只影響這次啟動；平常開發照舊用 python manage.py runserver。
# ============================================================
set -u
cd "$(dirname "$0")" || exit 1

PORT="${PORT:-8000}"
LOG_DIR=".demo"                       # 執行紀錄放這裡（已寫進 .gitignore）
mkdir -p "$LOG_DIR"

# ---------- 1. 檢查需要的東西 ----------
if [ ! -f .venv/bin/activate ]; then
  echo "✗ 找不到 .venv，請先照 README「一、快速開始」建立虛擬環境"; exit 1
fi
source .venv/bin/activate
if ! command -v cloudflared >/dev/null 2>&1; then
  echo "✗ 找不到 cloudflared，請先執行：brew install cloudflared"; exit 1
fi

# ---------- 2. SECRET_KEY：.env 裡沒有就自動產生一把 ----------
# 安全模式一定要有自己的金鑰（用來簽登入 Cookie）。只存在你電腦的 .env，不會上 GitHub。
if ! grep -q '^DJANGO_SECRET_KEY=' .env 2>/dev/null; then
  key=$(python -c 'import secrets; print(secrets.token_urlsafe(50))')
  printf '\n# demo.sh 自動產生（安全模式用的金鑰，不要公開）\nDJANGO_SECRET_KEY=%s\n' "$key" >> .env
  echo "✓ 已在 .env 產生 DJANGO_SECRET_KEY"
fi

# ---------- 3. 安全模式設定（只對這次啟動有效） ----------
export DJANGO_DEBUG=0                                       # 關掉除錯頁
export DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,.trycloudflare.com"
export DJANGO_CSRF_TRUSTED_ORIGINS="https://*.trycloudflare.com"
export DJANGO_SSL_REDIRECT=0     # Tunnel 網址本來就是 https，不用再轉址
export DJANGO_SERVE_MEDIA=1      # 後台上傳的衛教圖片也由 Django 提供

# ---------- 4. 關掉上次沒關乾淨的 ----------
# 只關「在 PORT 上等連線」的程式（不會誤關別的東西），以及上次 demo.sh 開的 Tunnel
old=$(lsof -ti "tcp:$PORT" -sTCP:LISTEN 2>/dev/null)
if [ -n "$old" ]; then
  echo "• 關掉原本占用 $PORT 的程式（PID $old）"
  kill $old 2>/dev/null; sleep 1
fi
pkill -f "cloudflared tunnel .*--url http://127.0.0.1:$PORT" 2>/dev/null

# ---------- 5. 資料庫與設定檢查 ----------
python manage.py migrate --noinput >"$LOG_DIR/migrate.log" 2>&1 \
  || { echo "✗ 資料庫更新失敗，內容如下："; cat "$LOG_DIR/migrate.log"; exit 1; }
python manage.py check >"$LOG_DIR/check.log" 2>&1 \
  || { echo "✗ 設定檢查失敗，內容如下："; cat "$LOG_DIR/check.log"; exit 1; }

# ---------- 6. 啟動 Django 與 Tunnel ----------
DJ=""; CF=""
cleanup() {
  echo; echo "正在關閉…"
  [ -n "$CF" ] && kill "$CF" 2>/dev/null
  [ -n "$DJ" ] && kill "$DJ" 2>/dev/null
  wait 2>/dev/null
  echo "✓ 網站和 Tunnel 都關掉了"
}
trap cleanup EXIT
trap 'exit 0' INT TERM

# --insecure：DEBUG=0 時讓 runserver 繼續提供 CSS／JS／語音檔
# --noreload：單一程式，Ctrl+C 才關得乾淨
# 127.0.0.1：只讓 Tunnel 連進來，同一個 Wi-Fi 的人不能繞過 https 直接連
python manage.py runserver --insecure --noreload "127.0.0.1:$PORT" >"$LOG_DIR/django.log" 2>&1 &
DJ=$!
# macOS：網站開著的時候不讓電腦睡眠（網站關掉後自動恢復），上台時不怕螢幕一暗網站就斷
command -v caffeinate >/dev/null 2>&1 && caffeinate -dims -w "$DJ" &

printf "• 啟動網站"
for _ in $(seq 1 20); do
  curl -s -o /dev/null "http://127.0.0.1:$PORT/" && break
  kill -0 "$DJ" 2>/dev/null || break
  printf "."; sleep 1
done
echo
if ! curl -s -o /dev/null "http://127.0.0.1:$PORT/"; then
  echo "✗ 網站沒有啟動成功，最後幾行紀錄："; tail -n 20 "$LOG_DIR/django.log"; exit 1
fi

# http2：學校／咖啡廳網路常擋 QUIC（之前遇過），直接用 http2 比較穩
cloudflared tunnel --no-autoupdate --protocol http2 --url "http://127.0.0.1:$PORT" >"$LOG_DIR/tunnel.log" 2>&1 &
CF=$!

printf "• 開啟 Tunnel（約 5～20 秒）"
URL=""
for _ in $(seq 1 45); do
  # 錯誤訊息裡也會出現 api.trycloudflare.com，要排除
  URL=$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG_DIR/tunnel.log" | grep -v '://api\.' | head -n 1)
  if [ -n "$URL" ] && grep -q "Registered tunnel connection" "$LOG_DIR/tunnel.log"; then break; fi
  kill -0 "$CF" 2>/dev/null || break
  printf "."; sleep 1
done
echo
if [ -z "$URL" ] || ! grep -q "Registered tunnel connection" "$LOG_DIR/tunnel.log"; then
  echo "✗ Tunnel 沒有開成功，最後幾行紀錄："
  tail -n 15 "$LOG_DIR/tunnel.log"
  if grep -q "429" "$LOG_DIR/tunnel.log"; then
    echo "→ 429 = 短時間內開太多次 Tunnel 了，等 5～10 分鐘再執行一次 ./demo.sh"
  fi
  exit 1
fi

# ---------- 7. 確認從外面連得到 ----------
printf "• 確認外部連線"
ok=""
for _ in $(seq 1 15); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "$URL/")
  [ "$code" = "200" ] && { ok=1; break; }
  printf "."; sleep 2
done
echo

cat <<EOF

============================================================
  ✅ 網站已開好，任何網路的手機都能開：

     $URL

  投影給台下掃：$URL/qr/
  管理後台：    $URL/admin/

  ・電腦上也請用上面的 https 網址開（安全模式下 http://127.0.0.1 無法登入）
  ・每次執行網址都會不同；這個終端機視窗不要關（網站開著時電腦不會自動睡眠，但不要闔上筆電）
  ・出錯時看：$LOG_DIR/django.log
  ・按 Ctrl+C 關閉
============================================================
EOF
python - "$URL" <<'PY'
import sys, qrcode
q = qrcode.QRCode(border=1)
q.add_data(sys.argv[1])
q.print_ascii(invert=True)
PY

if [ -z "$ok" ]; then
  echo "⚠️  這台電腦暫時連不到上面的網址（DNS 還沒更新）。手機通常可以直接開；"
  echo "   電腦也要開的話，執行：sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder"
fi

# 這台電腦連得到才自動打開，否則瀏覽器會把「找不到網址」記住，之後更難開
[ -n "$ok" ] && command -v open >/dev/null 2>&1 && open "$URL/qr/"

# ---------- 8. 一直開著，直到按 Ctrl+C 或其中一個停掉 ----------
while kill -0 "$DJ" 2>/dev/null && kill -0 "$CF" 2>/dev/null; do sleep 2; done
echo "⚠️  網站或 Tunnel 意外停止了，看 $LOG_DIR/django.log 與 $LOG_DIR/tunnel.log"
exit 1
