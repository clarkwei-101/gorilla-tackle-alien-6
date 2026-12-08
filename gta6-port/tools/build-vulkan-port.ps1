# 上游完整移植版 (gta6rt.exe, Vulkan 运行时) 的构建与运行
#
# 上游的 make_game.py 会依次做: check -> shaders -> assets -> runtime -> pipelines。
# 这个脚本把它包起来: 准备工具链环境变量, 跑 make_game.py, 再用 play.ps1 起游戏。
#
# 用法:
#   .\build-vulkan-port.ps1 -Stage shaders          # 只做着色器
#   .\build-vulkan-port.ps1 -Stage all               # 全部
#   .\build-vulkan-port.ps1 -Run                     # 用已构建好的产物起游戏
param(
    [ValidateSet("check", "shaders", "assets", "runtime", "pipelines", "all")]
    [string]$Stage = "all",
    [switch]$Run,
    [switch]$NoTui,
    [int]$Jobs = 0,
    [string]$Game = "F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK",
    [string]$Work = "F:\GTA6\CACHE\leonida-vk",
    [string]$Out = "F:\GTA6\CACHE\leonida-vk-port"
)

$ErrorActionPreference = "Continue"
$Repo = "F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy"
$Tools = "F:\GTA6\TOOLS"
$LogDir = "F:\GTA6\GTA6-PC\logs"
New-Item -ItemType Directory -Force $LogDir | Out-Null

# ---- 工具链: .NET 8 (rpf9dump), CMake, Ninja, Python 3.12 ----
$env:PATH = "$Tools\dotnet8;$Tools\cmake-3.31.6-windows-x86_64\bin;$Tools\ninja;$Tools\python312;$env:USERPROFILE\.cargo\bin;$env:PATH"
$env:DOTNET_ROOT = "$Tools\dotnet8"
$env:DOTNET_CLI_TELEMETRY_OPTOUT = "1"
$env:DOTNET_NOLOGO = "1"
$Python = "$Tools\python312\python.exe"

# ---- Vulkan: 加载器自己能在 DriverStore 里找到 NVIDIA 的 ICD, 但显式指一份更稳 ----
$nvidiaIcd = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository" -Directory -Filter "nv_dispi.inf_*" -ErrorAction SilentlyContinue |
    ForEach-Object { Join-Path $_.FullName "nv-vk64.json" } |
    Where-Object { Test-Path $_ } |
    Select-Object -First 1
if ($nvidiaIcd) { $env:VK_ICD_FILENAMES = $nvidiaIcd }

function Log([string]$Text) {
    $line = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $Text
    Write-Host $line
    Add-Content -Path $LogDir -Value $line -Encoding UTF8 -ErrorAction SilentlyContinue
}

Write-Host "================ Leonida Vulkan 完整移植版 ================"
Write-Host "仓库    : $Repo"
Write-Host "游戏    : $Game"
Write-Host "工作目录: $Work"
Write-Host "产物    : $Out"
Write-Host "dotnet  : $(& "$Tools\dotnet8\dotnet.exe" --version 2>&1)"
Write-Host "cmake   : $(& "$Tools\cmake-3.31.6-windows-x86_64\bin\cmake.exe" --version 2>&1 | Select-Object -First 1)"
Write-Host "ninja   : $(& "$Tools\ninja\ninja.exe" --version 2>&1)"
Write-Host "python  : $(& $Python --version 2>&1)"
Write-Host "Vulkan ICD: $(if ($nvidiaIcd) { $nvidiaIcd } else { '未找到(靠加载器自行发现)' })"
Write-Host ""

if (-not (Test-Path $Game)) {
    Write-Host "找不到游戏目录: $Game" -ForegroundColor Red
    Write-Host "候选:"
    Get-ChildItem "F:\GTA6\GAME" -Filter "game_scarlett_master.exe" -Recurse -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  $($_.DirectoryName)" }
    exit 1
}

if ($Run) {
    # ---- 起游戏 ----
    $build = Join-Path $Out "runtime\build-vk\RelWithDebInfo"
    $exe = Join-Path $build "gta6rt.exe"
    if (-not (Test-Path $exe)) {
        $exe = Join-Path $Out "runtime\build\RelWithDebInfo\gta6rt.exe"
    }
    if (-not (Test-Path $exe)) {
        Write-Host "找不到 gta6rt.exe, 先构建。" -ForegroundColor Red
        Get-ChildItem $Out -Filter "gta6rt.exe" -Recurse -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  找到: $($_.FullName)" }
        exit 1
    }
    Write-Host "运行时: $exe"
    Write-Host "着色器: $Work\shaders\spirv"
    $env:LEONIDA_D3D12 = "vulkan"
    $env:LEONIDA_SHADERS = "$Work\shaders\spirv"
    $env:LEONIDA_SAVE_DIR = "$Work\saves"
    $env:LEONIDA_OVERLAY = "$Work\overlay"
    $env:LEONIDA_DISPLAY_MODE = "2560x1440"
    $env:LEONIDA_KEYBOARD_PAD = "1"
    $env:LEONIDA_SKIP_INT3 = "1"
    $tables = Join-Path $Repo "d3d12\crates\leonida-formats\src\bcpack-tables.bin"
    if (Test-Path $tables) { $env:LEONIDA_BCPACK_TABLES = $tables }
    New-Item -ItemType Directory -Force "$Work\saves","$Work\overlay","$Work\logs" | Out-Null
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $trace = "$Work\logs\trace-$stamp.jsonl"
    & $exe --run "`"$Game\game_scarlett_master.exe`"" --game-dir "`"$Game`"" --overlay "`"$Work\overlay`"" --trace "`"$trace`"" 2>&1 |
        Tee-Object -FilePath "$Work\logs\run-$stamp.log"
    Write-Host "退出码: $LASTEXITCODE"
    exit $LASTEXITCODE
}

# ---- 构建 ----
$stages = if ($Stage -eq "all") { "shaders,assets,runtime,pipelines" } else { $Stage }
$args = @("-I", "make_game.py", "--game", $Game, "--out", $Out, "--work", $Work, "--stages", $stages, "--no-tui")
if ($Jobs -gt 0) { $args += @("--jobs", $Jobs) }

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$logFile = "$LogDir\build-vulkan-$stamp.log"
Write-Host "日志: $logFile"
Write-Host "阶段: $stages"
Write-Host ""

Push-Location $Repo
try {
    & $Python @args 2>&1 | Tee-Object -FilePath $logFile
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
Write-Host ""
Write-Host "构建退出码: $code"
if (Test-Path $logFile) {
    Write-Host "完整日志: $logFile"
    Write-Host "--- 各阶段日志 ---"
    Get-ChildItem "$Work\logs" -ErrorAction SilentlyContinue | Select-Object Name, Length | Format-Table -AutoSize
}
exit $code
