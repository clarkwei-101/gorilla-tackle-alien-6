# Starts the game with this machine's settings.
#
# The picture (resolution, upscaler and its mode, frame generation, Reflex)
# is in data\7952987A\settings.ini, which the game writes and the launcher
# reads; this script only says how the game is started.
#
#   .\run-tuned.ps1                     the game, at 1920x1080, 60 frames a second
#   .\run-tuned.ps1 -Resolution 2560x1440
#   .\run-tuned.ps1 -Preset 1440p       the 2560x1440 picture preset (see below)
#   .\run-tuned.ps1 -OwnCache           a cache of its own, so a second copy
#                                       of the game can run beside this one
#   .\run-tuned.ps1 -SeriesX            the game sees an Xbox Series X (the
#                                       default here is a Series S, which runs
#                                       faster on this machine)
#
# The picture presets (-Preset). Each one is a whole picture, not just a
# resolution: the resolution, the render size behind the upscaler, the
# frame generator and the picture's own settings in
# data\7952987A\settings.ini. The preset is applied FIRST, then any
# -Resolution / -Upscaler / -UpscalerMode / -FrameGenerator /
# -FrameGeneration given on the command line overrides it, so a preset can
# still be adjusted.
#
#   1080p  1920x1080, DLSS 'performance' (renders at half, 960x540), FSR
#          frame generation 2x. The everyday picture on this machine: it
#          is the one the frame rate was measured at (30 fps at 1080p).
#   1440p  2560x1440, DLSS 'quality' (renders at two thirds, 1706x960),
#          FSR frame generation 2x. Sharper than 1080p, and it is the
#          resolution this monitor can do. The frame is CPU-bound here
#          (measured 2026-12-08: the GPU was busy 4-10 ms of a 33 ms
#          frame), so expect fewer frames a second than 1080p.
#   4k     3840x2160, DLSS 'quality', FSR frame generation 2x. For a 4K
#          monitor; not what this machine should run.
#
# A preset only changes the picture. The stream budget, the console model
# and the input are the same for all of them.
param(
    # The console model the title sees. Series S by default on this machine:
    # the title then asks for less work of the host, and it made the frame
    # time measurably shorter (measured on the i5-12600KF / RTX 4060:
    # 22.5 fps as Series X, 27.5 fps as Series S at 1920x1080).
    [switch]$SeriesX,
    # The picture preset: 1080p, 1440p or 4k. Empty means: leave the
    # picture as it is and change nothing but what is asked for below.
    [ValidateSet('','1080p','1440p','4k')]
    [string]$Preset = '',
    # The title's streamed-texture budget, in MB. 0 leaves the title's own
    # budget alone, which is what it must be: lowering it (1000 was tried)
    # keeps the "americas" level from ever finishing streaming, and the
    # title sits on its own frame with 8-10 draw calls a frame, playable
    # but not playable - the world never arrives.
    [int]$StreamBudget = 0,
    [string]$Resolution = '',
    [switch]$SkipToIIS,
    [switch]$Intro,
    [switch]$OwnCache,
    # 'debug' logs the runtime's own debug lines too (the cinematic camera,
    # the input edges). 'info' is the normal level.
    [ValidateSet('info','debug','trace')]
    [string]$LogLevel = 'info',
    # The picture's settings (the upscaler and its mode, the frame generator).
    # Empty means: leave data\7952987A\settings.ini as it is.
    [string]$Upscaler = '',
    [string]$UpscalerMode = '',
    [string]$FrameGenerator = '',
    [string]$FrameGeneration = '',
    # The title's own arguments, given after the runtime's '--'. Empty means
    # the usual one: '-skipToIIS' unless -Intro is given. run-custom.ps1
    # passes its own -TitleArgs here, so there is still one code path.
    [string]$TitleArgs = '',
    # The automated playtest's live state file (GTA6-PC\tools\playtest.ps1).
    # The runtime writes what the game is doing there, so the harness can
    # check the game without guessing.
    [switch]$Playtest
)

$ErrorActionPreference = 'Stop'

# Where the Larp runtime lives. The default is this machine's own layout;
# set $env:GTA6_LARP_DIR (or pass -LarpDir) for another one. The paths are
# absolute on purpose: the runtime is started from its own `bin` folder (the
# working directory has to be the one that holds bin\D3D12\D3D12Core.dll),
# and the scripts here are meant to be run from anywhere.
$LarpDir = if ($env:GTA6_LARP_DIR) { $env:GTA6_LARP_DIR } else { 'F:\GTA6\Larp\Larp' }
$bin = Join-Path $LarpDir 'bin'
$here = $LarpDir

# --- The picture preset -------------------------------------------------
#
# The preset is a whole picture: the resolution, the render size behind
# the upscaler, the frame generator and the picture's own settings in
# data\7952987A\settings.ini. It is applied FIRST; the -Resolution /
# -Upscaler / -UpscalerMode / -FrameGenerator / -FrameGeneration given
# on the command line then override it, so a preset can still be
# adjusted.
#
#   1080p  1920x1080, DLSS 'performance' (renders at half), FSR 2x
#   1440p  2560x1440, DLSS 'quality' (renders at two thirds), FSR 2x
#   4k     3840x2160, DLSS 'quality', FSR 2x
#
# The render size behind the upscaler is what the picture's sharpness is
# made of. At 'performance' the title renders at half and DLSS makes up
# the rest, and the fine mips of a texture have to be picked out of a
# half-size render - which is one of the two causes of the textures
# flickering. 'quality' (two thirds) keeps enough of the detail that the
# mip choice stops jumping.
$presets = @{
    '1080p' = @{ Resolution = '1920x1080'; Upscaler = 'dlss'; UpscalerMode = 'performance'; FrameGenerator = 'fsr'; FrameGeneration = '2x' }
    '1440p' = @{ Resolution = '2560x1440'; Upscaler = 'dlss'; UpscalerMode = 'quality';    FrameGenerator = 'fsr'; FrameGeneration = '2x' }
    '4k'    = @{ Resolution = '3840x2160'; Upscaler = 'dlss'; UpscalerMode = 'quality';    FrameGenerator = 'fsr'; FrameGeneration = '2x' }
}
if ($Preset) {
    $p = $presets[$Preset]
    if (-not $Resolution)        { $Resolution        = $p.Resolution }
    if (-not $Upscaler)          { $Upscaler          = $p.Upscaler }
    if (-not $UpscalerMode)      { $UpscalerMode      = $p.UpscalerMode }
    if (-not $FrameGenerator)    { $FrameGenerator    = $p.FrameGenerator }
    if (-not $FrameGeneration)   { $FrameGeneration   = $p.FrameGeneration }
    Write-Host "preset: $Preset -> $($p.Resolution), $($p.Upscaler) $($p.UpscalerMode), $($p.FrameGenerator) $($p.FrameGeneration)"
}

$gameDir = (Get-Content (Join-Path $here 'game-dir.txt') -TotalCount 1).Trim()
$title  = Join-Path $gameDir 'game_scarlett_master.exe'
if (-not (Test-Path $title)) { throw "no game at ${title}" }

Get-ChildItem env:LARP_* | ForEach-Object { Remove-Item "env:$($_.Name)" }

# The log level, set after the wipe above (it clears LARP_* too).
# 'debug' adds the runtime's own debug lines: the cinematic camera's state,
# the input edges, the pads. 'trace' adds a line per call and is very loud.
$env:LARP_LOG = $LogLevel

# The automated playtest's state file. It is set after the wipe above, for
# the same reason the log level is: the wipe clears every LARP_* variable.
if ($Playtest) {
    $env:LARP_PLAYTEST = '1'
    $env:LARP_PLAYTEST_FILE = Join-Path $env:TEMP 'larp-playtest\state.json'
    Write-Host "playtest: the state is written to $env:LARP_PLAYTEST_FILE"
}

# The cache holds the shader cache and the dstorage store, and both are
# opened for writing: a second run on the same cache is refused the dstorage
# store and starts without it. -OwnCache gives this run a cache of its own.
$cache = Join-Path $here 'cache'
if ($OwnCache) { $cache = Join-Path (Split-Path $here -Parent) 'caches' "run-$PID" }

$env:LARP_CACHE_DIR   = $cache
$env:LARP_DATA_DIR    = Join-Path $here 'data'
$env:LARP_FRAME_RATE  = '60'
# An EMPTY resolution means: do not set LARP_RESOLUTION at all, and let
# data\7952987A\settings.ini's own resolution (3840x2160) be what the title
# uses. The runtime only takes LARP_RESOLUTION when it names one of the
# title's sizes, so an empty value is not set here rather than set to "".
if ($Resolution) { $env:LARP_RESOLUTION = $Resolution }
$env:LARP_DLSS_PATH   = Join-Path $bin 'dlss'
$env:LARP_FSR_PATH    = Join-Path $bin 'fsr'
$env:LARP_DS_TRIGGERS = '1'
$env:LARP_PROMPTS     = 'auto'
# The Z-ROX trainer page is NOT mapped. With it mapped, a mod menu that
# claims the shared page holds back the title's A, B, D-pad, LB and RB
# buttons - and A is exactly the button the title's "press any button"
# prompt waits for. No mod menu is installed here, so the page is left off.
$env:LARP_TRAINER     = '0'

# The mouse camera. Off by default the mouse turns the right stick, which
# feels like a console with a mouse. With 'direct' the runtime hooks the
# title's own look function and the mouse turns the camera 1:1 - no stick, no
# dead zone, no smoothing, no acceleration - which is how GTA VI plays on PC.
# LARP_MOUSE_CAMERA_SENS is the radian per mouse count at sensitivity 1.0;
# the runtime multiplies it by the sensitivity in controls.ini.
$env:LARP_MOUSE_CAMERA = 'direct'
$env:LARP_MOUSE_CAMERA_SENS = '0.0022'

# Keyboard & mouse as the control scheme, so the runtime never takes the
# keyboard for a gamepad's stand-in and never asks whether a pad is present.
$env:LARP_CONTROLS = 'mnk'

# The opening sequence. Two separate gates, and the game sits on one of them:
#
# 1. The Bink intro movie (3840x2160, 450 frames). This one is NOT skipped.
#
#    Skipping it (LARP_SKIP_INTRO=1) USED to freeze the game on the intro's
#    last frame - the "GET CASH NOW" key art - for ever: the runtime parked
#    a skipped movie on its last frame and answered BinkWait with 0, which
#    in the Bink API means "the frame's time has not come", so the title's
#    own end-of-movie check never fired. That is fixed now (the runtime
#    answers BinkWait and BinkShouldSkip with 1), but letting the movie
#    play out (about 15 s) ends it properly and costs nothing, so the
#    intro still plays. The log says:
#        Bink movie width=3840 height=2160 frames=450 looping=false skip=false
$env:LARP_SKIP_INTRO = '0'

# The title's own 30-second watchdog must not end the process. The runtime
# feeds that watchdog's heartbeat while the pipelines are being made and
# while the title is held, but a stall anywhere else (a stream-in, a long
# driver call) still trips it - and the result is the game closing by
# itself with no error. A real hang should stay a hang, so it can be seen
# and read, rather than turning into a silent exit.
$env:LARP_TITLE_WATCHDOG = '0'

# A stall is reported with every thread's stack after this many seconds
# without a frame (three times that, the stacks are dumped). The default
# is 20 s; it is set here so the report is in the log.
$env:LARP_STALL_S = '20'

# 2. The in-engine cinematic camera that follows (the runtime calls it
#    "cinematic_1470"). This one is NOT a movie - it is the game's camera
#    director - and it waits for a button the title reads from the pad.
#    The Windows input queue does not reach the title: larp reads input
#    through its own gameinput module, so a key pressed with SendInput (or by
#    a person pressing keys, once the game has focus) never gets there in the
#    way the cinematic needs. The script puts real Xbox buttons into the
#    title's hands: it plays on host pad slot 0, which the runtime then
#    presents to the title as a connected gamepad.
#
# The log says "input script: played on pad slot 0, which is connected from now on"
# when the script is read.
$script = Join-Path $here 'input.txt'
if (Test-Path $script) {
    # The runtime refuses the WHOLE script if the file starts with a UTF-8
    # BOM (the first line then reads as `<BOM>` and has no time in it):
    #     input script: refused, none is played
    # It says so in the log, but only once the game is already up. Check it
    # here, where a warning can still be acted on.
    $head = [System.IO.File]::ReadAllBytes($script)[0..([Math]::Min(2, (Get-Item $script).Length - 1))]
    if ($head.Length -ge 3 -and $head[0] -eq 0xEF -and $head[1] -eq 0xBB -and $head[2] -eq 0xBF) {
        Write-Warning "input.txt starts with a UTF-8 BOM - the runtime would refuse the whole script. Rewriting it without one."
        $t = [System.IO.File]::ReadAllText($script).TrimStart([char]0xFEFF)
        [System.IO.File]::WriteAllText($script, $t, (New-Object System.Text.UTF8Encoding($false)))
    }
    $env:LARP_INPUT_SCRIPT = $script
}

# The picture's settings live in the game's own settings.ini, which it reads
# at the start. The launcher decides them (the card's generation decides
# whether DLSS or FSR does the frame generation), so they are written here
# before the game starts.
$settings = Join-Path $env:LARP_DATA_DIR '7952987A\settings.ini'
if ($Upscaler -or $UpscalerMode -or $FrameGenerator -or $FrameGeneration) {
    if (-not (Test-Path $settings)) {
        Write-Warning "no settings.ini at $settings; the picture's settings are left alone"
    } else {
        $text = Get-Content $settings -Raw
        $want = @{}
        if ($Upscaler)         { $want['upscaler']         = $Upscaler }
        if ($UpscalerMode)     { $want['upscaler_mode']    = $UpscalerMode }
        if ($FrameGenerator)   { $want['frame_generator']  = $FrameGenerator }
        if ($FrameGeneration)  { $want['frame_generation'] = $FrameGeneration }
        foreach ($key in $want.Keys) {
            $value = $want[$key]
            # "off" for the upscaler means the title's own; for the frame
            # generator it means no frame generation.
            if ($text -match "(?m)^$key\s*=") {
                $text = [regex]::Replace($text, "(?m)^$key\s*=.*$", "$key = $value")
            } else {
                $text = $text.TrimEnd() + "`r`n$key = $value`r`n"
            }
            Write-Host "  $key = $value"
        }
        # Written WITHOUT a UTF-8 BOM on purpose. PowerShell 5.1's
        # Set-Content writes one, and the runtime's settings parser would
        # then read the first line of the file as "<BOM>[section]" and lose
        # the first key or section heading.
        [System.IO.File]::WriteAllText($settings, $text, (New-Object System.Text.UTF8Encoding($false)))
    }
}

# How long a frame waits for the pipelines it needs. Without this a frame
# waits for every pipeline being made, and the first minutes of a run stop
# for most of a second at a time while they are made (measured: the longest
# frame went from 790 ms to 18 ms with this, and the frame times after that
# did not change). Four milliseconds a frame keeps it to a hitch.
$env:LARP_PIPELINE_WAIT_MS = '4'

$logs = Join-Path $here 'logs'
New-Item -ItemType Directory -Force $env:LARP_CACHE_DIR, $env:LARP_DATA_DIR, $logs | Out-Null
$log = Join-Path $logs 'play.log'

# The working directory has to be the folder that holds bin\D3D12\D3D12Core.dll.
#
# larp.exe exports D3D12SDKPath = ".\D3D12\", and Windows resolves that path
# against the *working directory*, not against the executable's own folder.
# Run from anywhere else and Windows silently keeps its own Direct3D 12
# runtime instead of the Agility SDK: the module list then shows only
# C:\Windows\System32\d3d12.dll, with no D3D12Core.dll anywhere.
#
# What that costs: Windows' own runtime stops at shader model 6.5, and every
# translated pipeline here is shader model 6.6 -- those get refused, and the
# game closes seconds after it starts. (Measured: with the working directory
# set here, D3D12Core.dll from bin\D3D12\ is loaded; without it, it is not.)
Set-Location $bin

# The window. The title makes its own window at the output size, but on this
# machine it has come up as a 64-pixel sliver at the left edge of the desktop
# -- the splash was being drawn, but at a size where nothing could be read and
# the prompt that unblocks the game ("PRESS SPACE") could not be seen.
#
# LARP_DISPLAY_MODE takes "borderless" or "windowed" (the runtime's own
# display mode setting; there is no LARP_WINDOW_SIZE). Borderless fullscreen
# is the right choice here: the title's window is then the size of the
# desktop, the prompt is legible, and Alt+Enter still works.
$env:LARP_DISPLAY_MODE = 'borderless'

$args_ = @('run', "`"$title`"", '--execute')
# The console model. Series S is what this machine runs: the title asks the
# host for less work and the frame is measurably shorter. -SeriesX asks for
# the Series X (the default the runtime picks otherwise).
if (-not $SeriesX) { $args_ += @('--console', 'series-s') }
if ($StreamBudget -gt 0) { $args_ += @('--stream-budget', "$StreamBudget") }
$args_ += '--'
# The title's own arguments. -TitleArgs (run-custom.ps1's parameter) says
# exactly what to pass; without it the usual '-skipToIIS' is passed, unless
# -Intro is given and the intro is kept.
if ($TitleArgs) {
    foreach ($a in ($TitleArgs -split '\s+' | Where-Object { $_ })) { $args_ += $a }
} elseif (-not $Intro) {
    $args_ += '-skipToIIS'
}

Write-Host "LARP_RESOLUTION=$($env:LARP_RESOLUTION)  budget=$StreamBudget MB  pipeline wait=$($env:LARP_PIPELINE_WAIT_MS) ms"
$p = Start-Process -FilePath (Join-Path $bin 'larp.exe') -ArgumentList $args_ -NoNewWindow -PassThru `
    -RedirectStandardOutput $log -RedirectStandardError "$log.err"
$null = $p.Handle

# The title is HELD until every pipeline is built - 88,640 of them. With a
# warm cache that is about 45 seconds; the first ever run had to compile
# them all and took 29 minutes. The hold is not a dead end: the runtime
# keeps the input pressed during it and hands it to the title the moment the
# hold ends, so a "start" pressed while waiting still works.
#
#   "pipelines: every queued one is made, the title gets its input"
#   "gameinput: the hold has ended; the title is given the input it missed"
#
# That second line is the signal the game is in. Watch for it and say so.
$seenGame = $false
$seenPlay = $false
$started = Get-Date
$probe = if ($env:GTA6_PROBE_STATE) { $env:GTA6_PROBE_STATE } else { Join-Path (Split-Path $PSScriptRoot -Parent) 'tools\probe_state.py' }
while (-not $p.HasExited) {
    Start-Sleep -Seconds 3
    if (-not $seenGame) {
        $txt = Get-Content $log -Raw -ErrorAction SilentlyContinue
        if ($txt -and $txt -match 'render phases are built') {
            $seenGame = $true
            $waited = [int]((Get-Date) - $started).TotalSeconds
            Write-Host ''
            Write-Host "  管线的编译已经完成 (等了 $waited 秒), 游戏场景已载入, 可以开始操作了。" -ForegroundColor Green
            Write-Host '  (pipelines are built; the game scene is loaded - you can play now)' -ForegroundColor DarkGray
        }
    }
    # The pipeline hold only means the shaders are ready. The game is really
    # playable when the title has a local player and the gameplay camera is
    # the dominant one - read from the game's own memory. Say so when it is.
    if ($seenGame -and -not $seenPlay -and (Test-Path $probe)) {
        $out = & py -3 $probe 2>$null | Out-String
        if ($out -match 'CAMERA\s*:\s*dominant=\S+\s+gameplay=\S+\s+->\s*GAMEPLAY' -and
            $out -match 'LOCAL PLAYER\s*:\s*0x[1-9A-Fa-f]') {
            $seenPlay = $true
            Write-Host ''
            Write-Host "  已经进入可操作的游戏画面 (in gameplay - 本地玩家已创建, 游戏摄像机已接管)。" -ForegroundColor Green
            Write-Host '  (IN GAMEPLAY - the local player exists and the gameplay camera is dominant. You can play.)' -ForegroundColor DarkGray
            Write-Host '  左键点一下游戏窗口即可用鼠标转视角; WASD 移动, 左键开火, 右键瞄准。' -ForegroundColor DarkGray
            Write-Host '  (Left-click the game window once to capture the mouse for camera look; WASD to move.)' -ForegroundColor DarkGray
        }
    }
}

Get-Content "$log.err" -ErrorAction SilentlyContinue | Add-Content $log
Remove-Item -LiteralPath "$log.err" -ErrorAction SilentlyContinue
Write-Host "exit $($p.ExitCode)"
exit $p.ExitCode


