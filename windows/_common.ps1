# update.ps1 和 start.ps1 共用的函式（用 . 載入）

function Pause-End {
    Write-Host ''
    Read-Host '按 Enter 關閉這個視窗' | Out-Null
}

function Fail($msg) {
    Write-Host ''
    Write-Host "[X] $msg" -ForegroundColor Red
    Pause-End
    exit 1
}

# 背景網站由工作排程器執行，可能是系統管理員權限：重啟它需要系統管理員，不是的話自動跳出「是否允許」
function Ensure-Admin($scriptPath) {
    $p = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Host '需要系統管理員權限，請在跳出的視窗按「是」...'
        Start-Process powershell -Verb RunAs -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$scriptPath`"")
        exit 0
    }
}

$TaskName = 'BPHelper'      # 工作排程器裡開機自動啟動網站的工作
$Port = 8000

# 讓工作排程器的 BPHelper 指向「這個資料夾」的 windows\serve.py（只改動作，觸發時間等設定不變）
function Point-Task-Here {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $task) { return $false }
    $root = (Get-Location).Path
    $exe = Join-Path $root '.venv\Scripts\python.exe'
    $arg = '"' + (Join-Path $root 'windows\serve.py') + '"'
    $cur = $task.Actions | Select-Object -First 1
    if ($cur.Execute -ne $exe -or $cur.Arguments -ne $arg) {
        $action = New-ScheduledTaskAction -Execute $exe -Argument $arg -WorkingDirectory $root
        Set-ScheduledTask -TaskName $TaskName -Action $action | Out-Null
        Write-Host "     開機自動啟動已改成這個資料夾：$root"
    }
    return $true
}

# 關掉占用 port 的舊網站，再從工作排程器重新啟動，最後確認網站有回應
function Restart-Site {
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
        Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 1
    Start-ScheduledTask -TaskName $TaskName
    Write-Host -NoNewline '     等網站啟動'
    for ($i = 0; $i -lt 40; $i++) {
        try {
            Invoke-WebRequest -Uri "http://127.0.0.1:$Port/" -UseBasicParsing -TimeoutSec 2 | Out-Null
            Write-Host ''
            return $true
        } catch {
            Write-Host -NoNewline '.'
            Start-Sleep -Seconds 1
        }
    }
    Write-Host ''
    return $false
}

function Show-Url {
    if (Get-Command tailscale -ErrorAction SilentlyContinue) {
        tailscale funnel status
    }
}
