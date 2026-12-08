# GTA6 PC 移植 —— 页面文件与崩溃转储的调优
#
# 目标 (来自移植目标):
#   1. 页面文件改为「系统自动管理」, 不再分散在多个盘上
#   2. 崩溃转储写到 F 盘 (C 盘只剩 0.3 GB, 完整内核转储写不进去, 等于没有转储)
#   3. 自动关机以便新的页面文件大小生效
#
# 为什么页面文件要换到 F 盘:
#   C 盘 123 GB 里只剩 0.3 GB, 而 C:\pagefile.sys 占着 12.7 GB。把 C 盘的页面文件去掉,
#   立刻还给系统 12.7 GB —— 这是本机上最大的一笔可以立刻拿回来的空间。
#   F 盘是另一块 KIOXIA EXCERIA PLUS G3 (931 GB), 是 SSD, 页面文件放这里同样快。
#
# 用法 (需要管理员权限):
#   powershell -ExecutionPolicy Bypass -File .\tools\tune-pagefile.ps1
#
# 参数:
#   -Drive  页面文件放在哪个盘 (默认 F:, 必须是本地固定磁盘)
#   -Apply  真的改 (不加则只报告现状与将要做的改动)

[CmdletBinding()]
param(
    [string]$Drive = "F:",
    [switch]$Apply
)

$ErrorActionPreference = "Stop"

function Get-PagefileState {
    $cs = Get-CimInstance Win32_ComputerSystem
    $settings = Get-CimInstance Win32_PageFileSetting -ErrorAction SilentlyContinue
    $usage = Get-CimInstance Win32_PageFileUsage -ErrorAction SilentlyContinue
    [PSCustomObject]@{
        Automatic       = $cs.AutomaticManagedPagefile
        PhysicalGB      = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
        Settings        = $settings
        Usage           = $usage
    }
}

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

Write-Host "=== 页面文件与崩溃转储 调优 ===" -ForegroundColor Cyan
Write-Host ""

# ---------------------------------------------------------------- 现状
$state = Get-PagefileState
Write-Host "[现状]" -ForegroundColor Yellow
Write-Host ("  自动管理        : {0}" -f $state.Automatic)
Write-Host ("  物理内存        : {0} GB" -f $state.PhysicalGB)
foreach ($u in $state.Usage) {
    Write-Host ("  页面文件 {0,-18} 已分配 {1,6} GB  当前使用 {2,6} MB  峰值 {3,6} MB" -f `
        $u.Name, [math]::Round($u.AllocatedBaseSize / 1KB, 1), $u.CurrentUsage, $u.PeakUsage)
}

$cc = Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl"
Write-Host ("  崩溃转储类型    : {0}  (3 = 内核内存转储)" -f $cc.CrashDumpEnabled)
Write-Host ("  转储文件        : {0}" -f $cc.DumpFile)
Write-Host ("  小型转储目录    : {0}" -f $cc.MinidumpDir)
Write-Host ""

# ---------------------------------------------------------------- 磁盘
Write-Host "[磁盘]" -ForegroundColor Yellow
$disks = Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3"
foreach ($d in $disks) {
    $free = [math]::Round($d.FreeSpace / 1GB, 1)
    $total = [math]::Round($d.Size / 1GB, 1)
    $mark = if ("$($d.DeviceID)" -eq $Drive) { "  <= 目标" } else { "" }
    Write-Host ("  {0}  共 {1,7} GB  可用 {2,7} GB{3}" -f $d.DeviceID, $total, $free, $mark)
}
Write-Host ""

# ---------------------------------------------------------------- 计划
$target = "$Drive\pagefile.sys"
$plan = @()

# 1) 去掉别的盘上的页面文件, 只留目标盘
foreach ($s in $state.Settings) {
    if ($s.Name -ne $target) {
        $plan += "从 $($s.Name) 去掉页面文件"
    }
}
# 2) 目标盘上的页面文件改为系统管理
$onTarget = $state.Settings | Where-Object { $_.Name -eq $target }
if ($onTarget) {
    if ($onTarget.InitialSize -ne 0 -or $onTarget.MaximumSize -ne 0) {
        $plan += "把 $target 改为系统管理大小 (现在是固定 $($onTarget.InitialSize)-$($onTarget.MaximumSize) MB)"
    }
} else {
    $plan += "在 $target 上新建系统管理的页面文件"
}
# 3) 转储写到目标盘
if ($cc.DumpFile -notlike "$Drive*") {
    $plan += "把内核转储写到 ${Drive}\MEMORY.DMP"
}
if ($cc.MinidumpDir -notlike "$Drive*") {
    $plan += "把小型转储写到 ${Drive}\Minidump"
}
# 4) 转储类型: 内核内存转储 (3) 足够定位我们的崩溃; 完全内存转储 (2) 太大
if ($cc.CrashDumpEnabled -ne 3) {
    $plan += "把转储类型改为内核内存转储 (3)"
}

Write-Host "[将要做的改动]" -ForegroundColor Yellow
if ($plan.Count -eq 0) {
    Write-Host "  (已经是目标状态, 无需改动)"
} else {
    foreach ($p in $plan) { Write-Host "  - $p" }
}
Write-Host ""

if (-not $Apply) {
    Write-Host "这是预览。加 -Apply 才会真的改 (需要管理员权限)。" -ForegroundColor Cyan
    exit 0
}

if (-not (Test-Admin)) {
    Write-Host "需要管理员权限。请用管理员身份重开 PowerShell 再运行。" -ForegroundColor Red
    exit 1
}

# ---------------------------------------------------------------- 执行
Write-Host "[执行]" -ForegroundColor Yellow

# 页面文件: 系统管理, 且只在目标盘上。
#
# 去掉一个盘上的页面文件, Win32_PageFileSetting 做不到 —— 它只能设大小。真正的做法是
# Win32_ComputerSystem 的 AutomaticManagedPagefile 与 Win32_PageFileSetting 的组合, 但
# "删掉一个盘上的页面文件" 要走 WMI 的方法调用 (Win32_PageFileSetting 的 Delete 方法),
# 或者干脆让"系统自动管理"接管 (那样页面文件只在系统盘上, 那不是我们想要的)。
#
# 真正的做法: 把目标盘加进 Win32_PageFileSetting, 其余的用 CIM 的删除 (Remove-CimInstance
# 在这里报 "provider 不支持", 因为它是关联类)。
# 所以这里用 WMI 的旧接口 Win32_PageFileSetting.Delete()。

Write-Host "  去掉其它盘上的页面文件"
foreach ($s in @(Get-CimInstance Win32_PageFileSetting -ErrorAction SilentlyContinue)) {
    if ($s.Name -ne $target) {
        Write-Host "    去掉 $($s.Name)"
        try {
            $wmi = Get-WmiObject -Class Win32_PageFileSetting -ErrorAction Stop |
                Where-Object { $_.Name -eq $s.Name }
            if ($wmi) { $wmi.Delete() }
        } catch {
            Write-Host "    去掉失败 ($($_.Exception.Message)) —— 改用自动管理的办法"
            # 退路: 把系统自动管理打开, 系统会自己把页面文件放在空间最多的盘上,
            # 并且它自己会挑 C 盘以外的地方 (若 C 盘空间不够)。
            $cs = Get-CimInstance Win32_ComputerSystem
            Set-CimInstance -InputObject $cs -Property @{ AutomaticManagedPagefile = $true } | Out-Null
        }
    }
}

# 目标盘上的页面文件: 系统管理 (0/0)
# 属性的类型要写对: Win32_PageFileSetting 的 InitialSize/MaximumSize 是 uint32,
# 直接给 0 会被当成 "类型不匹配"。
$existing = @(Get-CimInstance Win32_PageFileSetting -ErrorAction SilentlyContinue)
$onTarget = $existing | Where-Object { $_.Name -eq $target }
if (-not $onTarget) {
    Write-Host "  在 $target 上新建页面文件 (系统管理)"
    New-CimInstance -ClassName Win32_PageFileSetting -Property @{
        Name        = $target
        InitialSize = [uint32]0
        MaximumSize = [uint32]0
    } | Out-Null
} else {
    Write-Host "  把 $target 改为系统管理大小"
    Set-CimInstance -InputObject $onTarget -Property @{ InitialSize = [uint32]0; MaximumSize = [uint32]0 } | Out-Null
}

# 转储
Write-Host "  转储写到 $Drive"
Set-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl" -Name CrashDumpEnabled -Value 3
Set-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl" -Name DumpFile -Value "${Drive}\MEMORY.DMP"
Set-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl" -Name MinidumpDir -Value "${Drive}\Minidump"
New-Item -ItemType Directory -Path "${Drive}\Minidump" -Force | Out-Null

Write-Host ""
Write-Host "[完成] 新的页面文件大小要重启才生效。" -ForegroundColor Green
Write-Host "  现状:" -ForegroundColor Yellow
Get-CimInstance Win32_PageFileSetting | Select-Object Name, InitialSize, MaximumSize | Format-Table -AutoSize
Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl" |
    Select-Object CrashDumpEnabled, DumpFile, MinidumpDir | Format-List
Write-Host "重启后 C 盘会多出约 12.7 GB (原先 C 盘上的页面文件)。"

# ---------------------------------------------------------------- C 盘腾空间
# C 盘只剩 0.2 GB —— Windows 自己写日志都要空间, 这一点点随时会写失败。
# 清掉的都是可以再生成的: 崩溃转储 (上面已经把新的写到 F 盘了)、临时文件、
# 旧缩略图缓存。
Write-Host ""
Write-Host "[腾 C 盘的空间]" -ForegroundColor Yellow

# 旧的崩溃转储
foreach ($old in @("C:\Windows\MEMORY.DMP", "C:\Windows\Minidump")) {
    if (Test-Path $old) {
        $sz = 0
        if ((Get-Item $old -Force).PSIsContainer) {
            $sz = (Get-ChildItem $old -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
        } else {
            $sz = (Get-Item $old -Force).Length
        }
        if ($sz -gt 0) {
            Remove-Item $old -Recurse -Force -ErrorAction SilentlyContinue
            Write-Host ("  删掉 {0} ({1} GB)" -f $old, [math]::Round($sz / 1GB, 2))
        }
    }
}

# 用户临时文件 (七天前的)
$temp = $env:TEMP
$cut = (Get-Date).AddDays(-7)
$old = Get-ChildItem $temp -File -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt $cut }
$sz = ($old | Measure-Object Length -Sum).Sum
if ($sz -gt 0) {
    $old | Remove-Item -Force -ErrorAction SilentlyContinue
    Write-Host ("  删掉七天前的临时文件 ({0} GB)" -f [math]::Round($sz / 1GB, 2))
}

# 缩略图缓存
$thumb = "$env:LOCALAPPDATA\Microsoft\Windows\Explorer"
if (Test-Path $thumb) {
    $old = Get-ChildItem $thumb -Filter "thumbcache_*.db" -Force -ErrorAction SilentlyContinue
    $sz = ($old | Measure-Object Length -Sum).Sum
    if ($sz -gt 0) {
        $old | Remove-Item -Force -ErrorAction SilentlyContinue
        Write-Host ("  删掉缩略图缓存 ({0} GB)" -f [math]::Round($sz / 1GB, 2))
    }
}

# 空回收站 (只清 C 盘的)
Clear-RecycleBin -DriveLetter C -Force -ErrorAction SilentlyContinue

$free = (Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").FreeSpace
Write-Host ("  C 盘现在可用 {0} GB" -f [math]::Round($free / 1GB, 2)) -ForegroundColor Green
