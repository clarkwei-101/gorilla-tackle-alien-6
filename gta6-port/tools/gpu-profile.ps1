# GTA6 PC 移植 —— 按显卡分档
#
# 探测显卡, 按代���与显存选档, 把结果写进 LEONIDA_* 环境变量。
# 目标兼容: RTX 20 / 30 / 40 / 50 系与 AMD RDNA2/3/4。
#
# 分档 (与 GTA6-PC\launcher\hwprofile.py 的分档一致):
#   RTX 50 系            : DLSS 上采样 + DLSS-G 帧生成 (原生)
#   RTX 40 系 (4070+)    : DLSS 上采样 + DLSS-G 帧生成 (原生)
#   RTX 40 系 (4060/4050): DLSS 上采样 + FSR 3 帧生成  (低端卡没有 DLSS-G)
#   RTX 30 系            : DLSS 上采样 + FSR 3 帧生成
#   RTX 20 系            : DLSS 上采样 (性能档) + FSR 3 帧生成, 世界渲染降到 480 行
#   AMD RDNA4            : FSR 3 上采样 + FSR 3 帧生成
#   AMD RDNA3            : FSR 3 上采样 + FSR 3 帧生成 (wave64 模拟)
#   AMD RDNA2            : FSR 3 上采样 + FSR 3 帧生成 (wave64 模拟, 精度近似)
#
# 关键的一点: 帧生成要有输入。标题的自身时域上采样器 (Series X 本来用的那个) 不交出深度与
# 运动矢量, 所以开着它就一帧也生成不出来。要让标题走 FidelityFX 上采样器:
#   LEONIDA_FSR_UPSCALER=1  (标题在所有主机档位上都用 FidelityFX)
#   LEONIDA_OWN_UPSCALER=1  会压过上面那个, 两者不能同时开
# DLSS 帧生成 (LEONIDA_FRAME_GEN) 则相反: 它要 Streamline 的交换链, 与 FidelityFX 的交换链
# 二者只能有一个拿住 present (见 leonida-gpu\src\fsr.rs 里 "DLSS Frame Generation has the
# presents" 那句)。
#
# 用法: & "F:\GTA6\GTA6-PC\tools\gpu-profile.ps1"
# 输出: 一行人类可读的说明 (给启动器显示), 环境变量留在当前会话里。

$ErrorActionPreference = "Continue"

function Get-GpuName {
    # Win32_VideoController 的 AdapterRAM 会溢出 (32 位), 真实显存另说, 这里只用名字。
    $name = ""
    try {
        $c = Get-CimInstance Win32_VideoController -ErrorAction Stop |
            Where-Object { $_.Name -and $_.Name -notmatch "(?i)remote|virtual|microsoft basic|parallels|hyper-v" } |
            Sort-Object -Property @{Expression = { if ($_.Name -match "(?i)nvidia|geforce|rtx|amd|radeon") { 0 } else { 1 } } } |
            Select-Object -First 1
        if ($c) { $name = $c.Name }
    } catch { }
    return $name
}

function Get-GpuVramMB {
    # nvidia-smi 给的是真实显存 (Win32_AdapterRAM 只有 4 GB 封顶, 会被截断)。
    $mb = 0
    $smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
    if ($smi) {
        try {
            $q = & nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>$null | Select-Object -First 1
            if ($q) { $mb = [int]$q }
        } catch { }
    }
    if ($mb -le 0) {
        try {
            $c = Get-CimInstance Win32_VideoController -ErrorAction Stop |
                Where-Object { $_.AdapterRAM -gt 0 } | Select-Object -First 1
            if ($c) { $mb = [math]::Round($c.AdapterRAM / 1MB) }
        } catch { }
    }
    return $mb
}

$name = Get-GpuName
$vram = Get-GpuVramMB
$low = ($name -replace '\s+', ' ').Trim().ToLower()
$note = ""
$profile = "generic"

# ---------------------------------------------------------------- NVIDIA
if ($low -match "rtx\s*(\d{3,4})\s*(ti|super)?") {
    $num = [int]$Matches[1]
    $gen = [math]::Floor($num / 1000)
    $hasDlssG = ($gen -ge 5) -or ($gen -eq 4 -and $num -ge 4070)

    if ($gen -ge 5) {
        $profile = "nvidia-rtx50"
        $env:LEONIDA_FRAME_GEN      = "2"          # DLSS-G 2X
        $env:LEONIDA_RENDER_SCALE   = "1.0"        # 原生 1440p (见下面的说明)
        $env:LEONIDA_OWN_UPSCALER   = "1"          # 标题自己的上采样器 (DLSS-G 要 Streamline 的交换链)
        $note = "RTX 50 系: 原生 1440p 渲染 + DLSS-G 帧生成 2X"
    }
    elseif ($gen -eq 4 -and $hasDlssG) {
        $profile = "nvidia-rtx40-high"
        $env:LEONIDA_FRAME_GEN      = "2"
        $env:LEONIDA_RENDER_SCALE   = "1.0"
        $env:LEONIDA_OWN_UPSCALER   = "1"
        $note = "RTX 40 系 (4070+): 原生 1440p 渲染 + DLSS-G 帧生成 2X"
    }
    else {
        # RTX 40 低端 (4060/4050) 与 RTX 30/20: 没有 DLSS-G, 改用 FSR 3 帧生成。
        # 上游的说法 (scripts\play-nvidia.ps1 的 "Series X" 那一段):
        #   "Frame generation alone keeps the title's own upscaler: its depth and
        #    motion vectors are the G-buffer pass's (leonida-gpu's fg.rs,
        #    LEONIDA_FG_GBUFFER)."
        #   "Series X with DLSS: experimental, the world is not lit on this path
        #    yet (the world is black with the HUD over it, 2026-11-27)."
        # 所以: 帧生成单独用时, 标题走自己的上采样器, 深度与运动矢量从 G-buffer 那一路来。
        # 走 FidelityFX 上采样器 (LEONIDA_FSR_UPSCALER=1) 那条路画面是黑的, 不能用。
        # 注意: 运行时认的是"设了且不是 0", 空字符串也算设了,
        # 所以要真正清掉只能 Remove-Item, 不能赋空串。
        Remove-Item Env:LEONIDA_UPSCALE       -ErrorAction SilentlyContinue
        Remove-Item Env:LEONIDA_FRAME_GEN     -ErrorAction SilentlyContinue
        Remove-Item Env:LEONIDA_FSR_UPSCALER  -ErrorAction SilentlyContinue
        $env:LEONIDA_FSR_FRAMEGEN   = "1"
        $env:LEONIDA_OWN_UPSCALER   = "1"
        # 【关键】渲染比例 = 1.0 (原生 1440p), 不再按代数压到 0.6667/0.6/0.5。
        # 原因见下面 AMD 段的同一段说明。
        $env:LEONIDA_RENDER_SCALE = "1.0"
        if ($gen -eq 4) {
            $note = "RTX 40 系 (4060/4050): 原生 1440p 渲染 + FSR 3 帧生成 2X"
        }
        elseif ($gen -eq 3) {
            $note = "RTX 30 系: 原生 1440p 渲染 + FSR 3 帧生成 2X"
        }
        else {
            $note = "RTX 20 系: 原生 1440p 渲染 + FSR 3 帧生成 2X"
        }
    }
}
# ---------------------------------------------------------------- AMD
elseif ($low -match "(rx\s*)?(\d{4})\s*(xtx|xt|gre)?") {
    # 靠名字里的年份猜代数: 7000-7999 是 RDNA3 (RX 7000), 9000-9999 是 RDNA4 (RX 9000),
    # 6000 是 RDNA2 (RX 6000)。
    $num = [int]$Matches[2]
    if ($num -ge 9000) { $rdna = 4 }
    elseif ($num -ge 7000) { $rdna = 3 }
    else { $rdna = 2 }
    $profile = "amd-rdna$rdna"
    # 帧生成单独用时, 标题走自己的上采样器 (深度与运动矢量从 G-buffer 那一路来)。
    # 注意: 运行时认的是"设了且不是 0", 空字符串也算设了,
    # 所以要真正清掉只能 Remove-Item, 不能赋空串。
    Remove-Item Env:LEONIDA_UPSCALE       -ErrorAction SilentlyContinue
    Remove-Item Env:LEONIDA_FRAME_GEN     -ErrorAction SilentlyContinue
    Remove-Item Env:LEONIDA_FSR_UPSCALER  -ErrorAction SilentlyContinue
    $env:LEONIDA_FSR_FRAMEGEN   = "1"
    $env:LEONIDA_OWN_UPSCALER   = "1"
    # 【关键】渲染比例 = 1.0 (原生 1440p), 不按代数压低。
    #
    # 上游 docs\findings.md L895-901 记录的 Series X 黑世界成因:
    #   "its upscaler was made for its shipped 1280x720 to 1920x1080 while the
    #    output is 3840x2160 here, so a later pass that reads that memory through
    #    a texture of its own of another size would find title memory nobody
    #    wrote (black), and the alias lookup asks for the same size."
    # 标题自己的上采样器是按 1280x720→1920x1080 做的。输出 1440p 而渲染比例
    # 又是 2/3 (960 行) 时, 后面读那个尺寸的 pass 会找到"没人写过的标题内存"
    # → 全黑只剩 HUD。
    #
    # 上游唯一在 Series X 1440p 上验证过的配方 (scripts\play-X-1440p.ps1):
    #   -SeriesX -Resolution 1440 → LEONIDA_OUTPUT=2560x1440
    #                                   LEONIDA_RENDER_SCALE=1.0
    #                                   LEONIDA_OWN_UPSCALER=1
    # 所以这里统一用 1.0。
    $env:LEONIDA_RENDER_SCALE = "1.0"
    if ($rdna -ge 4) {
        $note = "AMD RDNA4: 原生 1440p 渲染 + FSR 3 帧生成 2X"
    }
    elseif ($rdna -eq 3) {
        $note = "AMD RDNA3: 原生 1440p 渲染 + FSR 3 帧生成 2X (wave64 模拟)"
    }
    else {
        $note = "AMD RDNA2: 原生 1440p 渲染 + FSR 3 帧生成 2X (wave64 模拟, 精度近似)"
    }
}
else {
    $profile = "generic"
    # 认不出来: 走最保守的一档, 什么都不强求
    Remove-Item Env:LEONIDA_UPSCALE       -ErrorAction SilentlyContinue
    Remove-Item Env:LEONIDA_FRAME_GEN     -ErrorAction SilentlyContinue
    Remove-Item Env:LEONIDA_FSR_UPSCALER  -ErrorAction SilentlyContinue
    $env:LEONIDA_FSR_FRAMEGEN   = "1"
    $env:LEONIDA_OWN_UPSCALER   = "1"
    $env:LEONIDA_RENDER_SCALE   = "1.0"
    $note = "未能识别的显卡: 保守档 (原生 1440p + FSR 3 帧生成), 可在启动器里手动改"
}

# FSR 3 帧生成自己的缓冲要占显卡 1.5 到 2 GB, 运行时本来会用纹理填满卡 ——
# 给帧生成留出五分之一的预算 (上游 play-nvidia.ps1 里的同一句)。
if ($env:LEONIDA_FSR_FRAMEGEN -eq "1" -and -not $env:LEONIDA_TEXTURE_ROOM_PERCENT) {
    $env:LEONIDA_TEXTURE_ROOM_PERCENT = "80"
}

# ---------------------------------------------------------------- 显存相关的收紧
# 8 GB 及以下的卡: 关掉一些吃显存的东西
if ($vram -gt 0 -and $vram -le 8192) {
    $env:LEONIDA_LEVELS_ON_DEMAND = "1"
    $env:LEONIDA_WINDOWS_BAR_MB  = "1024"
    $env:LEONIDA_CARD_BUFFERS_MB = "1536"
}

# DLSS 帧生成与 FSR 帧生成不能同时要: 前者拿 Streamline 的交换链, 后者拿 FidelityFX 的。
# (运行时认的是"设了且不是 0", 空字符串也算设了, 所以只能 Remove-Item。)
if ($env:LEONIDA_FRAME_GEN) {
    Remove-Item Env:LEONIDA_FSR_FRAMEGEN -ErrorAction SilentlyContinue
}

Write-Host ("显卡: {0}  显存: {1} GB  档位: {2}" -f ($name -replace '\s+', ' '), [math]::Round($vram / 1024, 1), $profile)
Write-Host ("设置: {0}" -f $note)
