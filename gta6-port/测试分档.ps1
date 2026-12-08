# 分档逻辑的自测。
#
# 显卡检测跑在真机上, 别的机器的型号得靠喂进去测。所以这里把"按型号算档"
# 的那段单独拆出来, 一张一张卡过一遍, 看每一档是不是对的。
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File ".\测试分档.ps1"

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\GPU分档.ps1"

$fail = 0
$pass = 0

function Check {
    param($Name, $Vram, $Arch, $ExpectTier, $ExpectFg, $ExpectUpscaler, $ExpectBudget)
    $p = [pscustomobject]@{
        Name = $Name; Vendor = 'test'; Arch = $Arch; VramMb = $Vram; RamGb = 32
        Tier = ''; Resolution = ''; Upscaler = ''; UpscalerMode = ''
        FrameGen = ''; StreamBudget = 0; Notes = @()
    }
    Set-GpuTier -Profile $p | Out-Null

    $ok = ($p.Tier -eq $ExpectTier) -and ($p.FrameGen -eq $ExpectFg) -and
          ($p.Upscaler -eq $ExpectUpscaler) -and ($p.StreamBudget -eq $ExpectBudget)

    if ($ok) {
        $script:pass++
        Write-Host ("  [ok]   {0,-34} {1,-9} {2,-9} {3,-8} {4,5} MB" -f $Name, $p.Tier, $p.Arch, $p.FrameGen, $p.StreamBudget)
    } else {
        $script:fail++
        Write-Host ("  [FAIL] {0,-34} 得到 tier={1} fg={2} upscaler={3} budget={4}" -f $Name, $p.Tier, $p.FrameGen, $p.Upscaler, $p.StreamBudget) -ForegroundColor Red
        Write-Host ("         期望 tier={0} fg={1} upscaler={2} budget={3}" -f $ExpectTier, $ExpectFg, $ExpectUpscaler, $ExpectBudget) -ForegroundColor Red
    }
}

Write-Host ''
Write-Host '=== NVIDIA ==='
# Ada (RTX 40) and Blackwell (RTX 50) have DLSS frame generation in the
# hardware, but neither runtime can produce a frame with it: DLSS frame
# generation goes through NVIDIA Streamline, which is not bundled, so the
# device hand-over never completes and the swap chain never gets the
# frame-generation flag. The frame generator is FSR 3 everywhere; the
# upscaler on NVIDIA stays DLSS.
# 4090 24G Ada: 4K 档 (24GB 装得下)
Check 'RTX 4090'          24576 'ada'       'ultra'  'fsr'  'dlss' 6000
# 4060 8G Ada: 1080p, 预算 1000 (实测 5.1GB 会掉帧)
Check 'RTX 4060'           8188 'ada'       'medium' 'fsr'  'dlss' 1000
# 4070 12G Ada: 1440p
Check 'RTX 4070'          12288 'ada'       'medium' 'fsr'  'dlss' 2500
# 5090 32G Blackwell: 4K
Check 'RTX 5090'          32768 'blackwell' 'ultra'  'fsr'  'dlss' 6000
# 5080 16G Blackwell
Check 'RTX 5080'          16384 'blackwell' 'high'   'fsr'  'dlss' 4000
# 3090 24G Ampere: 同样是 FSR 3
Check 'RTX 3090'          24576 'ampere'    'ultra'  'fsr'  'fsr'  6000
# 3060 12G Ampere
Check 'RTX 3060'          12288 'ampere'    'medium' 'fsr'  'fsr'  2500
# 2070 8G Turing
Check 'RTX 2070'           8192 'turing'    'medium' 'fsr'  'fsr'  1000
# 1660 6G Turing
Check 'GTX 1660'           6144 'turing'    'low'    'fsr'  'fsr'  800

Write-Host ''
Write-Host '=== AMD ==='
# 7900 XTX 24G RDNA3: FSR 3 帧生成
Check 'RX 7900 XTX'       24576 'rdna3'     'ultra'  'fsr'  'fsr'  6000
# 7800 XT 16G RDNA3
Check 'RX 7800 XT'       16384 'rdna3'     'high'   'fsr'  'fsr'  4000
# 6800 XT 16G RDNA2: 只有 FSR 3 帧生成 (RDNA2 有 FSR 3)
Check 'RX 6800 XT'       16384 'rdna2'     'high'   'fsr'  'fsr'  4000
# 6700 XT 12G RDNA2
Check 'RX 6700 XT'       12288 'rdna2'     'medium' 'fsr'  'fsr'  2500
# 9070 16G RDNA4
Check 'RX 9070'          16384 'rdna4'     'high'   'fsr'  'fsr'  4000
# 6600 8G RDNA2
Check 'RX 6600'           8192 'rdna2'     'medium' 'fsr'  'fsr'  1000

Write-Host ''
Write-Host '=== 型号到代次的识别 ==='
$nameTests = @(
    @{ n = 'NVIDIA GeForce RTX 4060';        arch = 'ada' }
    @{ n = 'NVIDIA GeForce RTX 4090';        arch = 'ada' }
    @{ n = 'NVIDIA GeForce RTX 5090';        arch = 'blackwell' }
    @{ n = 'NVIDIA GeForce RTX 3080 Ti';     arch = 'ampere' }
    @{ n = 'NVIDIA GeForce RTX 2070 SUPER';  arch = 'turing' }
    @{ n = 'NVIDIA GeForce GTX 1660 Ti';     arch = 'turing' }
    @{ n = 'AMD Radeon RX 7900 XTX';         arch = 'rdna3' }
    @{ n = 'AMD Radeon RX 7800 XT';          arch = 'rdna3' }
    @{ n = 'AMD Radeon RX 6800 XT';          arch = 'rdna2' }
    @{ n = 'AMD Radeon RX 9070 XT';          arch = 'rdna4' }
    @{ n = 'Intel Arc A770';                 arch = 'xe' }
)
foreach ($t in $nameTests) {
    $arch = Get-GpuArch -Name $t.n
    if ($arch -eq $t.arch) {
        $pass++
        Write-Host ("  [ok]   {0,-30} -> {1}" -f $t.n, $arch)
    } else {
        $fail++
        Write-Host ("  [FAIL] {0,-30} -> {1} (期望 {2})" -f $t.n, $arch, $t.arch) -ForegroundColor Red
    }
}

Write-Host ''
Write-Host '=== 厂商识别 ==='
foreach ($t in @(
    @{ n = 'NVIDIA GeForce RTX 4060'; v = 'nvidia' },
    @{ n = 'AMD Radeon RX 7900 XTX';  v = 'amd' },
    @{ n = 'Intel Arc A770';          v = 'intel' }
)) {
    $v = Get-GpuVendor -Name $t.n
    if ($v -eq $t.v) { $pass++; Write-Host ("  [ok]   {0,-30} -> {1}" -f $t.n, $v) }
    else { $fail++; Write-Host ("  [FAIL] {0,-30} -> {1} (期望 {2})" -f $t.n, $v, $t.v) -ForegroundColor Red }
}

Write-Host ''
Write-Host ("通过 {0}, 失败 {1}" -f $pass, $fail)
if ($fail -gt 0) { exit 1 }
exit 0
