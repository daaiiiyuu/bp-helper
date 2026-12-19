# 血壓小幫手：一鍵開網站／重啟網站（Windows）— 由 start_windows.bat 呼叫
# 網站平常由工作排程器 BPHelper 開機自動在背景執行（windows\serve.py），不用開任何視窗。
# 這個檔用在：手動重啟網站、網站停了想再開。本檔存成 UTF-8（含 BOM）。
$ErrorActionPreference = 'Continue'
Set-Location (Split-Path $PSScriptRoot -Parent)
. "$PSScriptRoot\_common.ps1"
Ensure-Admin $PSCommandPath   # 傳入本檔路徑，提權後重新執行的是本檔
$Host.UI.RawUI.WindowTitle = '血壓小幫手：開網站'

Write-Host '============================================'
Write-Host '  血壓小幫手：一鍵開網站（背景執行＋Tailscale Funnel）'
Write-Host '============================================'
Write-Host ''
if (-not (Test-Path '.venv\Scripts\python.exe')) { Fail '找不到 .venv，請先雙擊 update_windows.bat' }

if (Point-Task-Here) {
    if (Restart-Site) {
        Write-Host '[OK] 網站在背景執行中，這個視窗可以關掉。' -ForegroundColor Green
        Write-Host '     電腦重開機後會自動啟動；網站的紀錄在 .demo\server.log'
        Write-Host ''
        Show-Url
    } else {
        Fail '網站沒有回應，請看 .demo\server.log 最後幾行'
    }
} else {
    Write-Host "[!] 工作排程器裡沒有 $TaskName：改成在這個視窗執行（關掉視窗網站就停止，紀錄寫在 .demo\server.log）。" -ForegroundColor Yellow
    Show-Url
    & .venv\Scripts\python.exe windows\serve.py
}
Pause-End
