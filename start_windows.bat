@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title 血壓小幫手：網站執行中（關掉這個視窗網站就會停止）
set "PORT=8000"

echo ============================================
echo   血壓小幫手：一鍵開網站（Windows＋Tailscale Funnel）
echo   關閉網站：關掉這個視窗，或按 Ctrl+C
echo ============================================
echo.

if not exist ".venv\Scripts\python.exe" (
  echo [X] 找不到 .venv，請先雙擊 update_windows.bat
  goto :fail
)
set "PYV=.venv\Scripts\python.exe"

rem ---- SECRET_KEY：.env 裡沒有就自動產生一把（只存在這台電腦，不會上 GitHub）----
findstr /b /c:"DJANGO_SECRET_KEY=" .env >nul 2>nul
if errorlevel 1 (
  "%PYV%" -c "import secrets; open('.env','a',encoding='utf-8').write('\n# start_windows.bat 自動產生（不要公開）\nDJANGO_SECRET_KEY='+secrets.token_urlsafe(50)+'\n')"
  echo [OK] 已在 .env 產生 DJANGO_SECRET_KEY
)

rem ---- 安全模式設定（只對這次啟動有效），跟 Mac 的 demo.sh 相同 ----
set "DJANGO_DEBUG=0"
rem .ts.net = Tailscale 給這台電腦的固定網址，例如 desktopatmyhome.xxxx.ts.net
set "DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,.ts.net"
set "DJANGO_CSRF_TRUSTED_ORIGINS=https://*.ts.net"
rem Funnel 網址本來就是 https，不用再轉址
set "DJANGO_SSL_REDIRECT=0"
rem 後台上傳的衛教圖片也由 Django 提供
set "DJANGO_SERVE_MEDIA=1"

rem ---- 關掉上次沒關乾淨、還占著 port 的網站 ----
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ('Stopping old server on port %PORT%, PID ' + $_.OwningProcess); Stop-Process -Id $_.OwningProcess -Force }"

echo [1/2] 更新資料庫、檢查設定...
"%PYV%" manage.py migrate --noinput
if errorlevel 1 goto :fail
"%PYV%" manage.py check
if errorlevel 1 goto :fail

echo.
echo [2/2] 對外網址（Tailscale Funnel）：
tailscale funnel status
echo     如果上面沒有出現 Funnel on，請用「系統管理員」開 PowerShell 執行一次：
echo     tailscale funnel --bg %PORT%
echo.
echo 網站啟動中，看到 Starting development server 就可以用了。
echo 這個視窗要一直開著；電腦也不要睡眠或關機。
echo.
rem --insecure：DEBUG=0 時讓 runserver 繼續提供 CSS／JS／語音檔
rem --noreload：單一程式，關視窗就關乾淨
rem 127.0.0.1：只讓 Funnel 連進來，同一個 Wi-Fi 的人不能繞過 https 直接連
"%PYV%" manage.py runserver --insecure --noreload 127.0.0.1:%PORT%
echo.
echo 網站已經停止。
pause
exit /b 0

:fail
echo.
echo 網站沒有啟動。請把上面的錯誤訊息截圖。
pause
exit /b 1
