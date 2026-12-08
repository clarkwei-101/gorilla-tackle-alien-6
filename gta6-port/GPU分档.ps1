# GPU 检测与分档。
#
# 依据显卡型号、显存与显存带宽, 决定:
#   - 输出分辨率
#   - 上采样器 (DLSS / FSR / 不用)
#   - 上采样档位 (internal render size)
#   - 帧生成 (DLSS-G / FSR 3 / 不用)
#   - 流送纹理预算 (VRAM 里的占用上限)
#
# 分档的依据是"显存装不装得下"和"这一代有没有帧生成":
#   - RTX 40 系 (Ada): 有 DLSS 帧生成
#   - RTX 50 系 (Blackwell): 有 DLSS 帧生成
#   - RTX 30 系 (Ampere): 没有 DLSS 帧生成, 用 FSR 3
#   - RTX 20 系 (Turing): 没有 DLSS 帧生成, 用 FSR 3
#   - AMD RDNA2/3/4: 用 FSR (RDNA3 起有 FSR 3 帧生成)
#
# 本文件只做检测和计算, 不启动任何东西, 可以单独测试。

# ---- 型号识别 ------------------------------------------------------------

function Get-GpuArch {
    <#
      .SYNOPSIS
        看型号的名字, 说出它是哪一代的。
      .DESCRIPTION
        NVIDIA: RTX 4090/4060/5070 -> ada / blackwell ;
                RTX 3080/3060 -> ampere ; RTX 2070/1660 -> turing
        AMD:    RX 9000 -> rdna4 ; RX 7000 -> rdna3 ; RX 6000 -> rdna2
      .OUTPUTS
        一个小写字符串: turing / ampere / ada / blackwell / rdna2 / rdna3 / rdna4 / xe / unknown
    #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Name)

    if ($Name -match 'NVIDIA|RTX|GeForce') {
        # 型号里的数字: RTX 4090 -> 4090 -> 40 系 ; RTX 3060 -> 30 系 ;
        # RTX 2080 Ti -> 20 系 ; RTX 5070 -> 50 系
        # 这里的 "代" 是型号前两位 (40/30/20/50), 所以 4090 要除以 100。
        if ($Name -match 'RTX\s*(\d{3,4})') {
            $num = [int]$Matches[1]
            $gen = if ($num -ge 1000) { [math]::Floor($num / 100) }   # 4090 -> 40
                   else              { [math]::Floor($num / 10)  }   # 660  -> 66 (无此卡)
            switch ($gen) {
                20 { return 'turing' }
                30 { return 'ampere' }
                40 { return 'ada' }
                50 { return 'blackwell' }
                default { return 'unknown' }
            }
        } elseif ($Name -match 'GTX\s*(\d{3,4})') {
            return 'turing'
        }
        return 'unknown'
    }

    if ($Name -match 'AMD Radeon') {
        if ($Name -match 'RX\s*(\d{4})') {
            $num = [int]$Matches[1]
            if ($num -ge 9000) { return 'rdna4' }
            if ($num -ge 7000) { return 'rdna3' }
            if ($num -ge 6000) { return 'rdna2' }
            return 'rdna1'
        }
        if ($Name -match 'Radeon.*\bPRO\b') { return 'rdna3' }
        return 'unknown'
    }

    if ($Name -match 'Intel Arc') { return 'xe' }
    return 'unknown'
}

function Get-GpuVendor {
    <#
      .SYNOPSIS
        看型号的名字, 说出它是哪一家的。
    #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Name)

    if ($Name -match 'NVIDIA|RTX|GeForce') { return 'nvidia' }
    if ($Name -match 'AMD Radeon')        { return 'amd' }
    if ($Name -match 'Intel Arc')         { return 'intel' }
    return 'unknown'
}

function Get-GpuProfile {
    <#
      .SYNOPSIS
        读出本机显卡的型号、显存与代数, 供分档用。
    #>
    [CmdletBinding()]
    param()

    $result = [pscustomobject]@{
        Name        = 'unknown'
        Vendor      = 'unknown'      # nvidia / amd / intel
        Arch        = 'unknown'      # turing / ampere / ada / blackwell / rdna2 / rdna3 / rdna4 / unknown
        VramMb      = 0
        RamGb       = 0
        # 由 VramMb 与 Arch 算出来的分档
        Tier        = 'unknown'
        Resolution  = '1920x1080'
        Upscaler    = 'default'      # default / dlss / fsr
        UpscalerMode = 'balanced'
        FrameGen    = 'off'          # off / dlss / fsr
        StreamBudget = 1000
        Notes       = @()
    }

    # --- 型号 ---
    # 可能有多个适配器 (核显 + 独显), 只取有名字的那个里的第一个, 而且
    # 名字里不要出现重复 (有些机器同一块卡会报两次)。
    $gpu = $null
    try {
        $gpu = Get-CimInstance Win32_VideoController -ErrorAction Stop |
            Where-Object { $_.Name -match 'NVIDIA GeForce|NVIDIA RTX|AMD Radeon|Intel Arc|Intel(R) Iris' } |
            Select-Object -First 1
    } catch { }
    if ($gpu) {
        # 同一个名字报两次时, 取一半: "NVIDIA GeForce RTX 4060 NVIDIA GeForce
        # RTX 4060" -> "NVIDIA GeForce RTX 4060"
        $raw = $gpu.Name.Trim()
        $half = [int]($raw.Length / 2)
        if ($raw.Length % 2 -eq 0 -and $raw.Substring(0, $half) -eq $raw.Substring($half)) {
            $raw = $raw.Substring(0, $half)
        }
        $result.Name = $raw
    }

    $n = $result.Name

    # --- 厂商与代数 ---
    $result.Vendor = Get-GpuVendor -Name $n
    $result.Arch   = Get-GpuArch   -Name $n

    # --- 显存 ---
    # Win32_VideoController 的 AdapterRAM 停在 4 GB, 所以先问驱动的注册表,
    # 再问 nvidia-smi (NVIDIA), 最后才退回 AdapterRAM。
    $vram = 0
    try {
        $sizes = Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}' -ErrorAction Stop |
            ForEach-Object {
                $q = (Get-ItemProperty $_.PSPath -Name 'HardwareInformation.qwMemorySize' -ErrorAction SilentlyContinue).'HardwareInformation.qwMemorySize'
                if ($q -and [uint64]$q -gt 0) { [uint64]$q }
            }
        $max = ($sizes | Measure-Object -Maximum).Maximum
        if ($max) { $vram = [int]($max / 1MB) }
    } catch { }

    if ($vram -le 0 -and $result.Vendor -eq 'nvidia') {
        try {
            $smi = & nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>$null |
                ForEach-Object { [int]$_ } | Sort-Object -Descending | Select-Object -First 1
            if ($smi) { $vram = [int]$smi }
        } catch { }
    }

    # AMD: 用 amd-smi 读显存的大小
    if ($vram -le 0 -and $result.Vendor -eq 'amd') {
        try {
            $smi = & amd-smi --showmeminfo vram --csv 2>$null
            if ($smi) {
                $mb = @($smi | Select-String -Pattern '(\d+)\s*MB' | ForEach-Object { [int]$Matches[1] }) | Sort-Object -Descending | Select-Object -First 1
                if ($mb) { $vram = [int]$mb }
            }
        } catch { }
    }

    if ($vram -le 0 -and $gpu) {
        try { if ($gpu.AdapterRAM) { $vram = [int]($gpu.AdapterRAM / 1MB) } } catch { }
    }
    $result.VramMb = $vram

    # --- 内存 ---
    try {
        $result.RamGb = [int]((Get-CimInstance Win32_ComputerSystem -ErrorAction Stop).TotalPhysicalMemory / 1GB)
    } catch { }

    # Set-GpuTier 把填好的档案原样还回来, 这里收下它, 不要让它再往
    # 输出流里漏一份 (否则 Get-GpuProfile 会返回两个对象)。
    $result = Set-GpuTier -Profile $result
    return $result
}

function Set-GpuTier {
    <#
      .SYNOPSIS
        按显存和代数把分档填好。
    #>
    [CmdletBinding()]
    param([Parameter(Mandatory)]$Profile)

    $v = $Profile.VramMb
    $a = $Profile.Arch

    # --- 帧生成 ---
    #
    # Ada (RTX 40) and Blackwell (RTX 50) do have DLSS frame generation in the
    # hardware, but neither runtime here can produce a frame with it:
    #
    #   * larp: DLSS frame generation runs through NVIDIA Streamline (the swap
    #     chain becomes Streamline's proxy and the generated frames come out of
    #     its presents). larp ships the NGX model (bin\dlss\nvngx_dlssg.dll) but
    #     no Streamline, so the device hand-over never completes --
    #     "Streamline: DLSS Frame Generation stays off: the device hand-over did
    #     not complete" -- and the swap chain never gets the frame-generation
    #     flag. Measured here: the GPU load with it on (55-58%) is the same as
    #     with it off (57-59%).
    #   * leonida: it asks for DLSS frame generation with LEONIDA_FRAME_GEN=2,
    #     which is the same Streamline path, and the runtime reports "frame
    #     generation: Streamline did not start; presenting without it".
    #
    # So the frame generator is FSR 3 everywhere. The upscaler on NVIDIA stays
    # DLSS -- upscaling and frame generation are separate things and DLSS
    # upscaling works on every NVIDIA card from the 20 series up.
    if ($a -in @('ada', 'blackwell')) {
        $Profile.FrameGen = 'fsr'
        $Profile.Upscaler  = 'dlss'
        $Profile.Notes += '这一代硬件有 DLSS 帧生成, 但两个运行时都出不了帧 (DLSS 帧生成要走 NVIDIA Streamline, 没随附), 所以帧生成用 FSR 3, 上采样还是 DLSS'
    } elseif ($a -in @('ampere', 'turing', 'rdna2', 'rdna3', 'rdna4')) {
        $Profile.FrameGen = 'fsr'
        $Profile.Upscaler  = 'fsr'
        $Profile.Notes += '这一代没有 DLSS 帧生成, 用 FSR 3 帧生成'
    } else {
        $Profile.FrameGen = 'off'
        $Profile.Notes += '代次不明, 不开帧生成'
    }

    # --- 分辨率: 由显存决定 ---
    if ($v -ge 23000)      { $Profile.Tier = 'ultra';  $Profile.Resolution = '3840x2160' }
    elseif ($v -ge 15000)  { $Profile.Tier = 'high';   $Profile.Resolution = '2560x1440' }
    elseif ($v -ge 10000)  { $Profile.Tier = 'medium'; $Profile.Resolution = '2560x1440' }
    elseif ($v -ge 7000)   { $Profile.Tier = 'medium'; $Profile.Resolution = '1920x1080' }
    elseif ($v -ge 4000)   { $Profile.Tier = 'low';    $Profile.Resolution = '1920x1080' }
    else                   { $Profile.Tier = 'minimum';$Profile.Resolution = '1280x720' }

    # --- 上采样档位: 由显存与内存决定 ---
    # 渲染分辨率低一点既省显存又快, 但 16GB 内存的主机装不下大包的流送纹理,
    # 所以显存够而内存不多时不要上采样档位太激进。
    #
    # 实测 (2026-12-08, i5-12600KF + RTX 4060 8GB): 帧是 CPU 瓶颈, 不是显卡
    # (一帧 42 ms 里显卡只占 4~10 ms)。所以降渲染分辨率对帧率帮助不大, 但
    # 'performance' 档 (渲染 960x540) 仍然带来约 10% 的提升 (22.5 -> 25 fps),
    # 显存也省下一块, 给流送纹理用。8GB 卡上用 performance。
    if ($v -ge 23000 -and $Profile.RamGb -ge 32) { $Profile.UpscalerMode = 'quality' }
    elseif ($v -ge 15000)                        { $Profile.UpscalerMode = 'balanced' }
    elseif ($v -ge 10000)                        { $Profile.UpscalerMode = 'balanced' }
    elseif ($v -ge 7000)                         { $Profile.UpscalerMode = 'performance' }
    else                                         { $Profile.UpscalerMode = 'performance' }

    # --- 流送纹理预算 ---
    # Series X 自己的预算是 6236 MB。
    #
    # 重要: 不要把这个预算压低! 实测 (2026-12-08, RTX 4060 8GB):
    # 把预算压到 1000 MB 时, 标题的 "americas" 关卡流送永远补不齐, 画面
    # 停在主菜单/过场里, 每帧只有 8~10 个 draw call (一张全屏图), 游戏
    # 根本进不去。给出标题自己的预算 (0 = 不传 --stream-budget) 之后,
    # 同一台机器上每帧 3000~5000 个 draw call, 关卡正常流入, HUD 正常
    # 出现, 可以真的操作角色。
    #
    # 8 GB 卡装不下 6236 MB 是不假, 但游戏是把流送内容分块流入的, 显存
    # 不够时它自己会换掉不要的那块; 硬压预算反而让关卡永远到不了。
    # 显存不够的真正解法是降分辨率/上采样, 不是削流送预算。
    if ($v -ge 23000)      { $Profile.StreamBudget = 6000 }
    elseif ($v -ge 15000)  { $Profile.StreamBudget = 4000 }
    elseif ($v -ge 10000)  { $Profile.StreamBudget = 2500 }
    elseif ($v -ge 7000)   { $Profile.StreamBudget = 0 }
    else                   { $Profile.StreamBudget = 0 }

    # --- 内存太少时的提醒 ---
    if ($Profile.RamGb -lt 24 -and $Profile.RamGb -gt 0) {
        $Profile.Notes += "内存只有 $($Profile.RamGb) GB, 页面文件要留给它 (见 TOOLS\系统调优-管理员运行.ps1)"
    }
    return $Profile
}

function Format-GpuProfile {
    <#
      .SYNOPSIS
        把分档结果写成中文, 给启动器和说明用。
    #>
    [CmdletBinding()]
    param([Parameter(Mandatory)]$Profile)

    $lines = @()
    $lines += "  显卡: $($Profile.Name)"
    $lines += "  代次: $($Profile.Arch)  显存: $($Profile.VramMb) MB  内存: $($Profile.RamGb) GB"
    $lines += "  档位: $($Profile.Tier) / $($Profile.Resolution) / 上采样 $($Profile.Upscaler) $($Profile.UpscalerMode)"
    $fg = switch ($Profile.FrameGen) { 'dlss' { 'DLSS 帧生成' } 'fsr' { 'FSR 3 帧生成' } 'off' { '不开' } default { $Profile.FrameGen } }
    $lines += "  帧生成: $fg   纹理预算: $($Profile.StreamBudget) MB"
    foreach ($n in $Profile.Notes) { $lines += "  注意: $n" }
    return $lines
}
