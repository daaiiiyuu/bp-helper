# 血壓小幫手：一鍵更新（Windows）— 由 update_windows.bat 呼叫
# 用 PowerShell 寫：批次檔在中文 Windows 上用 UTF-8 會把中文訊息切壞（'…' is not recognized）。
# 本檔存成 UTF-8（含 BOM），Windows PowerShell 5.1 才會正確讀中文。
$ErrorActionPreference = 'Continue'
Set-Location (Split-Path $PSScriptRoot -Parent)
. "$PSScriptRoot\_common.ps1"
Ensure-Admin $PSCommandPath   # 傳入本檔路徑，提權後重新執行的是本檔
$Host.UI.RawUI.WindowTitle = '血壓小幫手：一鍵更新'

Write-Host '============================================'
Write-Host '  血壓小幫手：一鍵更新（Windows）'
Write-Host '  抓 GitHub 最新版 → 安裝套件 → 更新資料庫 → 重啟網站'
Write-Host '============================================'
Write-Host ''

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Fail '找不到 git，請先安裝 Git for Windows：https://git-scm.com/download/win'
}
$py = $null
if (Get-Command py -ErrorAction SilentlyContinue) { $py = @('py', '-3') }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $py = @('python') }
if (-not $py) { Fail '找不到 Python，請到 https://www.python.org/downloads/ 安裝，安裝時勾選 Add python.exe to PATH' }

Write-Host '[1/5] 從 GitHub 下載最新版...'
git pull --ff-only
if ($LASTEXITCODE -ne 0) { Fail 'git pull 失敗。常見原因：這台電腦的程式碼被改過，或沒有網路。執行 git status 看看哪些檔案被改了。' }

$venvPy = '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) {
    Write-Host '[2/5] 第一次執行：建立虛擬環境 .venv...'
    if ($py.Count -gt 1) { & $py[0] $py[1] -m venv .venv } else { & $py[0] -m venv .venv }
    if ($LASTEXITCODE -ne 0) { Fail '建立虛擬環境失敗' }
} else {
    Write-Host '[2/5] 虛擬環境已存在'
}

Write-Host '[3/5] 安裝套件...'
& $venvPy -m pip install --disable-pip-version-check -q -r windows\requirements.txt
if ($LASTEXITCODE -ne 0) { Fail '套件安裝失敗，請確認網路' }

Write-Host '[4/5] 更新資料庫、檢查設定...'
& $venvPy manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { Fail '資料庫更新失敗，請把上面的錯誤訊息截圖' }
& $venvPy manage.py check
if ($LASTEXITCODE -ne 0) { Fail '設定檢查失敗，請把上面的錯誤訊息截圖' }
if (-not (Test-Path '.env')) {
    Write-Host '[!] 這台電腦還沒有 .env：拍照辨識不能用。把 .env.example 複製成 .env，填 GEMINI_API_KEY。' -ForegroundColor Yellow
}

Write-Host '[5/5] 重啟網站...'
if (Point-Task-Here) {
    if (Restart-Site) {
        Write-Host '[OK] 更新完成，網站已經用新版重新啟動！' -ForegroundColor Green
        Show-Url
    } else {
        Fail '網站沒有回應，請看 .demo\server.log 最後幾行'
    }
} else {
    Write-Host "[!] 找不到工作排程器的 $TaskName，網站不會自動重啟。請雙擊 start_windows.bat 開網站。" -ForegroundColor Yellow
}
Pause-End
