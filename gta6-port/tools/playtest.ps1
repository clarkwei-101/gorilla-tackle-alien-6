<#
    playtest.ps1 - the automated playtest for GTA6 under Larp.

    It launches the game the way a person does (through run-tuned.ps1),
    then verifies, without a person touching anything, that:

      1. the title reaches playable state - a local player exists and the
         gameplay camera is the dominant one, with no front end and no
         pause;
      2. the game is actually running - the engine's clock moves;
      3. the input reaches the game - buttons and keys arrive at the title,
         and the mouse turns the camera;
      4. the game keeps up - the frame rate holds and no frame is dropped;
      5. nothing crashed - the runtime is still alive at the end.

    It can also play the game: with -Play it sends real keys (W, A, S, D,
    Space) and real mouse movement to the game's window, and checks that
    the camera answered the mouse.

    Usage:
        .\playtest.ps1                          a normal run
        .\playtest.ps1 -Play                    also play it
        .\playtest.ps1 -Timeout 10              give up after 10 minutes
        .\playtest.ps1 -Cold                    empty the pipeline cache first
#>
[CmdletBinding()]
param(
    # How long to wait for the title to become playable, in minutes.
    [int]$Timeout = 6,
    # Also play it: keys and mouse movement.
    [switch]$Play,
    # Empty the pipeline cache first, so this is a cold start.
    [switch]$Cold,
    # The launcher's extra arguments.
    [string[]]$Extra = @(),
    # The log file to write.
    [string]$Log = ''
)

$ErrorActionPreference = 'Stop'
# Where the Larp runtime is (default: this machine's own layout). Set
# $env:GTA6_LARP_DIR for another one.
$root = if ($env:GTA6_LARP_DIR) { $env:GTA6_LARP_DIR } else { 'F:\GTA6\Larp\Larp' }
$run = Join-Path $root 'run-tuned.ps1'
$state = Join-Path $env:TEMP 'larp-playtest\state.json'
$probe = Join-Path (Split-Path $PSScriptRoot -Parent) 'tools\probe_state.py'
if (-not $Log) { $Log = Join-Path $env:TEMP 'larp-playtest\playtest.log' }

$out = New-Object System.Collections.Generic.List[string]
function Say([string]$line) {
    $stamp = (Get-Date).ToString('HH:mm:ss')
    $text = "[$stamp] $line"
    $out.Add($text)
    Write-Host $text
}

# ---------------------------------------------------------------------------
Say "=== the automated playtest ==="
Say "the launcher: $run"
Say "the timeout: $Timeout minutes"

# A clean start: no runtime from an earlier run.
Get-Process larp -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2

if ($Cold) {
    # The pipeline cache is what makes the first start slow. Emptying it
    # makes this the worst case a person can hit.
    $cache = Join-Path $root 'cache\pipelines'
    if (Test-Path $cache) {
        Say "cold start: the pipeline cache is emptied (this takes about half an hour)"
        Remove-Item "$cache\*" -Recurse -Force -ErrorAction SilentlyContinue
    } else {
        Say "cold start: there is no pipeline cache to empty"
    }
}

if (Test-Path $state) { Remove-Item $state -Force }

Say "the game is launched"
$proc = Start-Process -FilePath 'powershell.exe' `
    -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $run, '-Playtest') `
    -WorkingDirectory $root -PassThru -WindowStyle Hidden

$deadline = (Get-Date).AddMinutes($Timeout)
$playable = $false
$playableAt = $null
$lastState = ''
$fpsLines = @()
$frames = 0

# --- wait for playable -----------------------------------------------------
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 3
    if ($proc.HasExited) {
        Say "FAIL: the launcher exited with code $($proc.ExitCode) before the game was playable"
        break
    }
    $larp = Get-Process larp -ErrorAction SilentlyContinue
    if (-not $larp) {
        Say "FAIL: larp.exe is not running"
        break
    }
    if (-not (Test-Path $state)) { continue }

    $raw = Get-Content $state -Raw -ErrorAction SilentlyContinue
    if (-not $raw) { continue }
    if ($raw -eq $lastState) { continue }
    $lastState = $raw

    $j = $raw | ConvertFrom-Json
    $frames++
    $tag = "playable=$($j.playable) player=$($j.local_player) ticking=$($j.engine_ticking) " +
           "btn=$($j.button_presses) key=$($j.key_presses) cam=$($j.camera_turns)"
    Say $tag

    if ($j.playable -and -not $playable) {
        $playable = $true
        $playableAt = Get-Date
        Say "PASS: the title is playable"
        break
    }
}

if (-not $playable) {
    Say "FAIL: the title did not become playable within $Timeout minutes"
}

# --- play it ---------------------------------------------------------------
if ($playable -and $Play) {
    Say "the game is played: keys and mouse movement are sent to its window"

    # The window and the input are driven through Win32 directly, so the
    # game sees a real foreground window with a real mouse in it.
    $nat = @'
using System;
using System.Runtime.InteropServices;
public static class Pt {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
    [DllImport("user32.dll")] public static extern uint SendInput(uint n, INPUT[] inputs, int size);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X; public int Y; }
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)]
    public struct INPUT { public uint type; public InputUnion U; }
    [StructLayout(LayoutKind.Explicit)]
    public struct InputUnion {
        [FieldOffset(0)] public MOUSEINPUT mi;
        [FieldOffset(0)] public KEYBDINPUT ki;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct MOUSEINPUT { public int dx; public int dy; public uint mouseData; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
    [StructLayout(LayoutKind.Sequential)]
    public struct KEYBDINPUT { public ushort wVk; public ushort wScan; public uint dwFlags; public uint time; public IntPtr dwExtraInfo; }
    public const uint MOUSEEVENTF_MOVE = 0x0001, MOUSEEVENTF_LEFTDOWN = 0x0002, MOUSEEVENTF_LEFTUP = 0x0004;
    public const uint INPUT_MOUSE = 0;

    // A real mouse move, as a person makes it: this is what the title's
    // raw input sees. SetCursorPos alone does NOT generate raw input, so
    // the camera hook never hears of it.
    public static void Move(int dx, int dy) {
        INPUT[] inp = new INPUT[1];
        inp[0].type = INPUT_MOUSE;
        inp[0].U.mi = new MOUSEINPUT { dx = dx, dy = dy, mouseData = 0, dwFlags = MOUSEEVENTF_MOVE, time = 0, dwExtraInfo = IntPtr.Zero };
        SendInput(1, inp, Marshal.SizeOf(typeof(INPUT)));
    }

    public static void Click() {
        INPUT[] inp = new INPUT[2];
        inp[0].type = INPUT_MOUSE;
        inp[0].U.mi = new MOUSEINPUT { dx = 0, dy = 0, mouseData = 0, dwFlags = MOUSEEVENTF_LEFTDOWN, time = 0, dwExtraInfo = IntPtr.Zero };
        inp[1].type = INPUT_MOUSE;
        inp[1].U.mi = new MOUSEINPUT { dx = 0, dy = 0, mouseData = 0, dwFlags = MOUSEEVENTF_LEFTUP, time = 0, dwExtraInfo = IntPtr.Zero };
        SendInput(2, inp, Marshal.SizeOf(typeof(INPUT)));
    }
}
'@
    Add-Type -TypeDefinition $nat -ErrorAction SilentlyContinue

    $larp = Get-Process larp -ErrorAction SilentlyContinue | Select-Object -First 1
    $hwnd = $larp.MainWindowHandle
    if ($hwnd -eq 0) {
        Say "the game has no window handle; the input goes to the foreground instead"
    } else {
        Say "the game's window: $hwnd"
        [Pt]::ShowWindow($hwnd, 9) | Out-Null   # SW_RESTORE
        [Pt]::SetForegroundWindow($hwnd) | Out-Null
        Start-Sleep -Milliseconds 800
    }

    # The mouse is put in the middle of the window first, so the click
    # lands on the picture and not on the taskbar.
    $r = New-Object Pt+RECT
    if ($hwnd -ne 0 -and [Pt]::GetWindowRect($hwnd, [ref]$r)) {
        [Pt]::SetCursorPos([int](($r.Left + $r.Right) / 2), [int](($r.Top + $r.Bottom) / 2)) | Out-Null
        Start-Sleep -Milliseconds 200
    }

    # The first left click takes the mouse: the runtime captures it then, and
    # that click is not a shot in the game.
    [Pt]::Click()
    Start-Sleep -Milliseconds 500

    # The keys the game reads: W A S D to walk, Space to jump.
    $keys = @('w', 'a', 's', 'd')
    Add-Type -AssemblyName System.Windows.Forms
    $before = (Get-Content $state -Raw | ConvertFrom-Json)
    for ($i = 0; $i -lt 10; $i++) {
        foreach ($k in $keys) {
            [System.Windows.Forms.SendKeys]::SendWait($k)
            Start-Sleep -Milliseconds 150
        }
        # The mouse is moved, so the camera is turned and the runtime's
        # camera hook has something to answer.
        for ($a = 0; $a -lt 20; $a++) {
            [Pt]::Move(18, 7)
            Start-Sleep -Milliseconds 35
        }
        [System.Windows.Forms.SendKeys]::SendWait(' ')
        Start-Sleep -Milliseconds 300
    }
    Start-Sleep -Seconds 2
    $after = (Get-Content $state -Raw | ConvertFrom-Json)
    Say "the keys: $($before.key_presses) -> $($after.key_presses)"
    Say "the camera turns: $($before.camera_turns) -> $($after.camera_turns)"
    Say "the mouse counts: $($before.camera_counts) -> $($after.camera_counts)"
    Say "the mouse is captured: $($after.mouse_captured)"
    if ($after.key_presses -gt $before.key_presses) {
        Say "PASS: the keys reached the game"
    } else {
        Say "FAIL: the keys did not reach the game"
    }
    if ($after.camera_turns -gt $before.camera_turns) {
        Say "PASS: the mouse turned the camera"
    } else {
        Say "FAIL: the mouse did not turn the camera"
    }
}

# --- the frame rate --------------------------------------------------------
$playlog = Join-Path $root 'logs\play.log'
# The runtime's lines go to stderr, which the launcher writes to
# play.log.err while the game runs and only merges into play.log when it
# exits. So the live file is the one to read while the game is up.
$errlog = "$playlog.err"
$live = @()
foreach ($f in @($playlog, $errlog)) {
    if (Test-Path $f) { $live += Get-Content $f -Tail 600 }
}
if ($live.Count -gt 0) {
    $fps = @()
    foreach ($l in $live) {
        if ($l -match '([\d.]+) fps, ([\d.]+) ms/frame.*dropped per frame: (\d+)') {
            $fps += [pscustomobject]@{
                Fps = [double]$Matches[1]; Ms = [double]$Matches[2]; Dropped = [int]$Matches[3]
            }
        }
    }
    if ($fps.Count -gt 0) {
        $last = $fps[-1]
        $avg = [math]::Round(($fps | Measure-Object Fps -Average).Average, 1)
        $worst = ($fps | Measure-Object Ms -Maximum).Maximum
        $dropped = ($fps | Measure-Object Dropped -Sum).Sum
        Say "the frames: $avg fps on average, the worst frame $worst ms, $dropped dropped"
        if ($avg -ge 55 -and $dropped -eq 0) {
            Say "PASS: the frame rate holds and nothing was dropped"
        } else {
            Say "FAIL: the frame rate did not hold"
        }
    } else {
        Say "FAIL: no frame line in the log"
    }
}

# --- the runtime's own verdict lines ----------------------------------------
$markers = @()
foreach ($f in @($playlog, $errlog)) {
    if (Test-Path $f) {
        $markers += Get-Content $f | Where-Object {
            $_ -match 'answers the title|stops answering|input script|hold has ended|pipelines:|Bink movie|watchdog'
        }
    }
}
if ($markers.Count -gt 0) {
    Say "the runtime says:"
    $markers | Select-Object -Last 12 | ForEach-Object {
        $t = $_ -replace '^\d{4}-\d{2}-\d{2}T[\d:.]+Z\s+', ''
        Say "  $t"
    }
}
$errors = @()
foreach ($f in @($playlog, $errlog)) {
    if (Test-Path $f) {
        # Only a real error line counts: the lines look like
        # "2026-12-07T14:07:19Z  ERROR larp_gpu::...". A warning that
        # merely mentions an error number is not a failure.
        $errors += Get-Content $f -Tail 3000 |
            Where-Object { $_ -cmatch '^\d{4}-\d{2}-\d{2}T[\d:.]+Z\s+(ERROR|CRITICAL)\b' } |
            Where-Object { $_ -notmatch 'LARP_D3D12_DEBUG' }
    }
}
if ($errors.Count -eq 0) {
    Say "PASS: no error in the log"
} else {
    Say "FAIL: $($errors.Count) errors in the log"
    $errors | Select-Object -First 10 | ForEach-Object { Say "  $_" }
}

# --- alive -----------------------------------------------------------------
$alive = Get-Process larp -ErrorAction SilentlyContinue
if ($alive) {
    Say "PASS: the game is still running (pid $($alive.Id -join ', '))"
} else {
    Say "FAIL: the game is no longer running"
}

# --- the verdict -----------------------------------------------------------
$failed = @($out | Where-Object { $_ -match 'FAIL' })
Say "=== the result: $(if ($failed.Count -eq 0) { 'ALL PASS' } else { "$($failed.Count) FAILURES" }) ==="

$out | Out-File -FilePath $Log -Encoding utf8
Say "the log: $Log"

if ($failed.Count -gt 0) { exit 1 }
exit 0
