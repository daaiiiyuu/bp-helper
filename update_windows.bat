@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title 血壓小幫手：一鍵更新

echo ============================================
echo   血壓小幫手：一鍵更新（Windows）
echo   做的事：抓 GitHub 最新版、安裝套件、更新資料庫
echo ============================================
echo.

where git >nul 2>nul
if errorlevel 1 (
  echo [X] 找不到 git，請先安裝 Git for Windows：https://git-scm.com/download/win
  goto :fail
)

rem ---- 找 Python：優先用 py 啟動器，沒有再用 python ----
set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
  where python >nul 2>nul
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  echo [X] 找不到 Python，請先到 https://www.python.org/downloads/ 安裝，安裝時勾選 Add python.exe to PATH
  goto :fail
)

echo [1/4] 從 GitHub 下載最新版...
git pull --ff-only
if errorlevel 1 (
  echo [X] git pull 失敗。常見原因：這台電腦的程式碼被改過，或沒有網路。
  echo     執行 git status 看看哪些檔案被改了。
  goto :fail
)

if not exist ".venv\Scripts\python.exe" (
  echo [2/4] 第一次執行：建立虛擬環境 .venv...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo [X] 建立虛擬環境失敗
    goto :fail
  )
) else (
  echo [2/4] 虛擬環境已存在
)

echo [3/4] 安裝套件（requirements.txt）...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
  echo [X] 套件安裝失敗，請確認網路
  goto :fail
)

echo [4/4] 更新資料庫、檢查設定...
".venv\Scripts\python.exe" manage.py migrate --noinput
if errorlevel 1 (
  echo [X] 資料庫更新失敗，請把上面的錯誤訊息截圖
  goto :fail
)
".venv\Scripts\python.exe" manage.py check
if errorlevel 1 goto :fail

echo.
if not exist ".env" (
  echo [!] 這台電腦還沒有 .env：拍照辨識不能用。
  echo     把 .env.example 複製一份改名成 .env，在 GEMINI_API_KEY= 後面貼上 Key。
  echo.
)
echo [OK] 更新完成！
echo     網站如果正在執行，請關掉那個視窗，再重新開一次網站，新版才會生效。
echo.
pause
exit /b 0

:fail
echo.
echo 更新沒有完成，網站維持原本的版本。
pause
exit /b 1
