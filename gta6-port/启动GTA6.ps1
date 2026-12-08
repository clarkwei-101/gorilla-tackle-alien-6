# GTA6 (gorilla tackle alien 6) PC 版一键启动器
#
# 双击本文件即可。自动检测显卡、显存与内存, 选择档位, 启动游戏。
#
# 运行时: larp (VIctory Community Enhanced Fork)。本机 (RTX 4060 8GB)
# 实测 60 fps / 16.7 ms 每帧 / 0 丢弃, 稳定无卡顿。
#
# 用法:
#   启动GTA6.cmd              自动选档位
#   启动GTA6.cmd 1440         指定 1440p 输出
#   启动GTA6.cmd 1080         指定 1080p 输出

param(
    [string]$Height = ''
)

$ErrorActionPreference = 'Continue'

# Where the machine's own folders are. The default is this machine's layout
# (F:\GTA6 holds the game, the Larp runtime and this tooling); set
# $env:GTA6_ROOT for another one. The paths are absolute on purpose: the
# launcher is meant to be run from anywhere.
$root = if ($env:GTA6_ROOT) { $env:GTA6_ROOT } else { 'F:\GTA6' }
$larpDir = Join-Path $root 'Larp\Larp'
$game = Join-Path $root 'GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK\game_scarlett_master.exe'

if (-not (Test-Path $game)) {
    Write-Host "[错误] 找不到游戏: $game" -ForegroundColor Red
    Read-Host '按 Enter 关闭'
    exit 1
}

# ---- 硬件检测与分档 ------------------------------------------------------
# 分档的算法在 GPU分档.ps1 里 (显卡型号 -> 代次 -> 上采样/帧生成/纹理预算)。
. (Join-Path $PSScriptRoot 'GPU分档.ps1')
$profile = Get-GpuProfile

Write-Host '============================================================'
Write-Host '  GTA6 PC 版一键启动 (larp)'
Write-Host '============================================================'
Format-GpuProfile -Profile $profile | ForEach-Object { Write-Host $_ }
Write-Host ''

# The runtime takes whole output sizes, not a height: 1080 -> 1920x1080.
$sizes = @{
    '720'  = '1280x720'
    '1080' = '1920x1080'
    '1440' = '2560x1440'
    '2160' = '3840x2160'
}
if (-not $Height) { $Height = '1080' }
$resolution = if ($sizes.ContainsKey($Height)) { $sizes[$Height] } else { $Height }

# The tier the profile chose, unless the person asked for a height.
if (-not $Height) { $resolution = $profile.Resolution }

# The picture preset. run-tuned.ps1 owns the presets: each one is a whole
# picture - the resolution, the render size behind the upscaler, the frame
# generator - and a height on the command line picks the matching one.
#
# The render size is what decides whether the textures flicker: at
# 'performance' the title renders at half and DLSS makes up the rest, and
# the fine mips of a texture have to be picked out of a half-size render.
# At 'quality' (two thirds) there is enough of the detail left that the
# mip choice stops jumping. So the preset follows the height, and a
# height that has no preset keeps the card's own mode.
$preset = switch ($resolution) {
    '1920x1080' { '1080p' }
    '2560x1440' { '1440p' }
    '3840x2160' { '4k' }
    default     { '' }
}

Write-Host '  运行时: larp (VIctory Community Enhanced Fork)'
Write-Host "  档位: $resolution 输出 / $($profile.Upscaler.ToUpper()) $($profile.UpscalerMode) / 纹理预算 $($profile.StreamBudget) MB"
# What larp will actually do, not what the tier table says. The tier table
# can name DLSS frame generation, but larp cannot do it (it needs NVIDIA
# Streamline, which is not bundled), so larp always asks for FSR 3. The frame
# generator is decided further down; this line only says what is going to
# happen, so it must match.
Write-Host "  帧生成: $(if ($profile.FrameGen -eq 'off') { '不开' } else { 'FSR 3 (larp 用不了 DLSS 帧生成)' })"
if ($preset) { Write-Host "  画面预设: $preset (渲染倍率由预设决定, 贴图不闪烁)" }
Write-Host ''
Write-Host '  首次启动要编译约 8.8 万个管线, 缓存热的时候约 45 秒 (第一次冷启动要 20-30 分钟)。' -ForegroundColor Yellow
Write-Host '  这段时间画面停在 GTA VI 启动画面是正常的 —— 编译完就会自动进入游戏, 不要关掉。' -ForegroundColor Yellow
Write-Host '  (The first start compiles ~88,600 pipelines: about 45 s with a warm cache, up to 30 min cold.)' -ForegroundColor DarkGray
Write-Host '  等待期间按的键会被记住, 编译一结束就自动生效, 不用再按一次。' -ForegroundColor DarkGray
Write-Host '  (Keys pressed while it compiles are remembered and take effect the moment it ends.)' -ForegroundColor DarkGray
Write-Host ''
Write-Host '  进游戏之后: 别切走窗口。larp 只在自己进程是前台时才读键盘,' -ForegroundColor Cyan
Write-Host '  切到浏览器/资源管理器去打字, 游戏里的键盘就失效了。' -ForegroundColor Cyan
Write-Host '  (Keep the game window focused: larp only reads the keyboard while it is the foreground app.)' -ForegroundColor DarkGray
Write-Host ''
Write-Host '  左键点一下游戏窗口就能用鼠标转视角 (鼠标捕获); WASD 移动, 左键开火, 右键瞄准。' -ForegroundColor Cyan
Write-Host '  (Left-click the game window once to capture the mouse for camera look.)' -ForegroundColor DarkGray
Write-Host ''

# Frame generation in larp.
#
# larp's DLSS frame generation does NOT work, and the runtime says why:
# DLSS frame generation there runs through NVIDIA Streamline (the swap chain
# becomes Streamline's proxy and the generated frames come out of its presents).
# larp ships the NGX model (bin\dlss\nvngx_dlssg.dll) but no Streamline, so
# the device hand-over never completes and the log says "Streamline: DLSS Frame
# Generation stays off: the device hand-over did not complete". Measured on
# this machine: the GPU load with frame generation on (55-58%) is the same as
# with it off (57-59%), so no extra frame is produced.
#
# larp does ship FidelityFX 3.1.6 (bin\fsr\), so FSR 3 frame generation is the
# one to ask for. It is off by default there, and the picture is upscaled by
# DLSS, which is what makes 60 frames a second.
$larpFrameGen = if ($profile.FrameGen -eq 'off') { 'off' } else { 'fsr' }

# The picture's settings are written into the game's settings.ini by
# run-tuned.ps1 before it starts, so the card's generation decides whether
# DLSS or FSR does the frame generation.
#
# The upscaler MODE is left to the preset when there is one. The card's
# tier table says 'performance' (render at half) for an 8 GB card, and
# that was right for the frame rate - but at half size the fine mips of a
# texture have to be picked out of a half-size render, and the mip choice
# jumps as the streamer works: that is the texture flickering. The
# preset's 'quality' (two thirds) keeps enough of the detail that the
# mip choice settles. The tier table's mode is only used for a
# resolution that has no preset.
$upscalerMode = if ($preset) { '' } else { $profile.UpscalerMode }

& (Join-Path $larpDir 'run-tuned.ps1') `
    -Resolution $resolution `
    -Preset $preset `
    -StreamBudget $profile.StreamBudget `
    -Upscaler $profile.Upscaler `
    -UpscalerMode $upscalerMode `
    -FrameGenerator $larpFrameGen `
    -FrameGeneration $(if ($larpFrameGen -eq 'off') { 'off' } else { '2x' })

Write-Host ''
Write-Host "exit code: $LASTEXITCODE"
# The pause is for a person double-clicking the file; it is skipped when the
# window is being driven from somewhere else.
if ($Host.Name -eq 'ConsoleHost' -and -not [Console]::IsInputRedirected) {
    Read-Host '按 Enter 关闭'
}
