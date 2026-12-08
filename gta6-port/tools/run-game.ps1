# 启动 GTA6 (PC 版) 并把日志写到 logs\run-<时间戳>.log
# 用法: & "F:\GTA6\GTA6-PC\tools\run-game.ps1" [-Console series-x] [-Seconds 120]
param(
    [string]$Console = "series-x",
    [int]$Seconds = 0,
    [string]$LogName = ""
)

$ErrorActionPreference = "Continue"
. "F:\GTA6\GTA6-PC\tools\dotenv.ps1"

$LeonidaRoot = "F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy\d3d12"
# 用 diag 版 (优化构建)。若不存在, 回落到 debug 版, 再回落就自己构建。
$Exe = "$LeonidaRoot\target\diag\leonida.exe"
if (-not (Test-Path $Exe)) {
    $Exe = "$LeonidaRoot\target\debug\leonida.exe"
}
if (-not (Test-Path $Exe)) {
    Write-Host "没找到 leonida.exe, 现在构建 (diag)..."
    Push-Location $LeonidaRoot
    & cargo build --profile diag --bin leonida 2>&1 | Select-Object -Last 8
    Pop-Location
    $Exe = "$LeonidaRoot\target\diag\leonida.exe"
}
$GameExe = "F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe"
$LogDir = "F:\GTA6\GTA6-PC\logs"

# 主机档位写进环境: 命令行 --console 也会给, 但环境里留一份, 日志里就能对上。
# 关键: 这里必须显式覆盖掉上一次残留的 LEONIDA_CONSOLE (例如 series-s)。
$env:LEONIDA_CONSOLE = $Console

if (-not $LogName) {
    $LogName = "run-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".log"
}
$LogPath = Join-Path $LogDir $LogName

Write-Host "启动: $Console   日志: $LogPath"
Set-Location $LeonidaRoot

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $Exe
$psi.Arguments = "run `"$GameExe`" --execute --console $Console"
$psi.WorkingDirectory = $LeonidaRoot
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true

$p = New-Object System.Diagnostics.Process
$p.StartInfo = $psi
$sb = New-Object System.Text.StringBuilder
$null = Register-ObjectEvent -InputObject $p -EventName OutputDataReceived -Action {
    if ($EventArgs.Data) { $null = $Event.MessageData.AppendLine($EventArgs.Data) }
} -MessageData $sb
$null = Register-ObjectEvent -InputObject $p -EventName ErrorDataReceived -Action {
    if ($EventArgs.Data) { $null = $Event.MessageData.AppendLine($EventArgs.Data) }
} -MessageData $sb

$null = $p.Start()
$p.BeginOutputReadLine()
$p.BeginErrorReadLine()

# 边跑边写: 崩溃时进程没了, 之前的内容还在文件里 (不是只在退出后才落盘)。
# 追加模式, 每个事件处理器自己 flush。
$writer = [System.IO.StreamWriter]::new($LogPath, $false, [System.Text.UTF8Encoding]::new($false))
$writer.AutoFlush = $true
$lock = New-Object System.Object
$null = Register-ObjectEvent -InputObject $p -EventName OutputDataReceived -Action {
    if ($null -ne $EventArgs.Data) {
        $lock.SyncRoot.Lock()
        try { $writer.WriteLine($EventArgs.Data) } catch {}
        $lock.SyncRoot.Unlock()
    }
} -MessageData @{ Writer = $writer; Lock = $lock }
$null = Register-ObjectEvent -InputObject $p -EventName ErrorDataReceived -Action {
    if ($null -ne $EventArgs.Data) {
        $lock.SyncRoot.Lock()
        try { $writer.WriteLine($EventArgs.Data) } catch {}
        $lock.SyncRoot.Unlock()
    }
} -MessageData @{ Writer = $writer; Lock = $lock }

if ($Seconds -gt 0) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while (-not $p.HasExited -and (Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
    }
    if (-not $p.HasExited) {
        Write-Host "时间到，结束进程。"
        try { $p.Kill($true) } catch {}
    }
    Start-Sleep -Seconds 2
} else {
    $p.WaitForExit()
}

Get-EventSubscriber | Unregister-Event -ErrorAction SilentlyContinue
try { $writer.Flush(); $writer.Close() } catch {}
$sb.ToString() | Out-File -FilePath "$LogPath.tail" -Encoding utf8
Remove-Item "$LogPath.tail" -Force -ErrorAction SilentlyContinue
Write-Host "退出码: $($p.ExitCode)"
Write-Host "日志: $LogPath"
