# 修复 NVIDIA Vulkan ICD 的注册与驱动文件部署（需要管理员权限）
#
# 症状: vulkaninfo 列出 0 个物理设备; HKLM\SOFTWARE\Khronos\Vulkan\Drivers 键不存在。
# 原因: NVIDIA 驱动已安装 (DriverStore\nv_dispi.inf_*), 但用户态图形文件 (nvwgf2umx.dll /
#       nv-vk64.json 等) 未复制到 System32, Vulkan ICD 注册表项也没写。
# 做法: 1) 把缺失的图形驱动文件从 DriverStore 复制到 System32;
#       2) 写 HKLM\SOFTWARE\Khronos\Vulkan\Drivers\<name> = <json 路径>;
#       3) 写 HKLM\SOFTWARE\Khronos\Vulkan\ExplicitLayers (可选)。
#
# 用法: 右键"以管理员身份运行",或由普通权限的 PowerShell 用:
#   powershell -ExecutionPolicy Bypass -File .\fix-vulkan-icd.ps1 -Elevate
$ErrorActionPreference = "Stop"

# 本脚本自己写日志: 以管理员权限运行时 stdout 不好重定向。
$LogFile = "F:\GTA6\GTA6-PC\logs\fix-vulkan-icd.log"
New-Item -ItemType Directory -Force (Split-Path $LogFile) | Out-Null
$LogFile = "$LogFile.txt"

function Write-Log([string]$Text) {
    $line = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $Text
    Write-Log $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-Admin)) {
    Write-Log "需要管理员权限,正在请求提升..."
    Start-Process -FilePath "powershell.exe" `
        -ArgumentList @("-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"") `
        -Verb RunAs -Wait
    exit $LASTEXITCODE
}

Write-Log "以管理员权限运行。"

$store = "C:\Windows\System32\DriverStore\FileRepository\nv_dispi.inf_amd64_c8bc842500fab35b"
if (-not (Test-Path $store)) {
    throw "找不到 NVIDIA 驱动仓库目录: $store"
}

Write-Log "=== 1. 复制缺失的图形驱动文件到 System32 ==="
# 这些是 D3D12/Vulkan/OpenGL/光追的用户态驱动; Windows 11 也会从 DriverStore 解析, 复制是保险做法。
$files = @(
    "nvwgf2umx.dll", "nvwgf2um.dll", "nvoglv64.dll", "nvoglv32.dll", "nvvkscv64.dll",
    "nvoptix.dll", "nvngx.dll", "nvngx_dlssg.dll", "nvcuda64.dll", "nvcuda32.dll",
    "nvcudart_hybrid64.dll", "nvcuda_loader64.dll", "nvcuda_loader32.dll",
    "libnvidia-gpucomp.so", "libnvidia-glvkspirv.so", "libnvidia-tileiras.so",
    "libnvidia-ptxjitcompiler.so.1", "libnvidia-nvvm.so.4", "libnvidia-nvvm70.so.4",
    "libnvidia-ml.so.1", "libnvidia-ml_loader.so", "libnvidia-encode.so.1",
    "libnvidia-ngx.so.1", "libnvidia-opticalflow.so.1",
    "nvapi64.dll", "nvapi.dll", "nvml.dll", "nvml_loader.dll",
    "nvdisps.dll", "nvldumdx.dll", "nvldumd.dll", "nvspcap64.dll", "nvspcap32.dll",
    "NvPresent64.dll", "nvshext.dll", "nvtwk_if64.dll", "nvwss.dll", "nvwssr.dll",
    "nv3dappshext.dll", "nv3dappshextr.dll", "nvAIDVC.dll", "nvAIHDR.dll",
    "nvDirectSR.dll", "nvdrsdb.bin", "nvcubins.bin", "nvcoproc.bin",
    "nv-gpucomp", "nv-vk32.json", "nv-vk64.json", "nv-vksc64.json"
)
$copied = 0; $skipped = 0
foreach ($f in $files) {
    $src = Join-Path $store $f
    $dst = Join-Path "C:\Windows\System32" $f
    if (-not (Test-Path $src)) { $skipped++; continue }
    if (Test-Path $dst) { $skipped++; continue }
    try {
        Copy-Item -Path $src -Destination $dst -Force -ErrorAction Stop
        Write-Log "  复制 $f"
        $copied++
    } catch {
        Write-Log "  跳过 $f : $($_.Exception.Message)"
    }
}
Write-Log "复制了 $copied 个文件, 跳过 $skipped 个 (已存在或不在仓库)"

Write-Log ""
Write-Log "=== 2. 写 Vulkan ICD 注册表项 ==="
$icdKey = "HKLM:\SOFTWARE\Khronos\Vulkan\Drivers"
if (-not (Test-Path $icdKey)) { New-Item -Path $icdKey -Force | Out-Null }
$icdJson = Join-Path $store "nv-vk64.json"
if (-not (Test-Path $icdJson)) {
    # 退回到 System32 里的那份
    $icdJson = "C:\Windows\System32\nv-vk64.json"
}
New-ItemProperty -Path $icdKey -Name "NVIDIA" -Value $icdJson -PropertyType String -Force | Out-Null
Write-Log "  NVIDIA = $icdJson"

$layerKey = "HKLM:\SOFTWARE\Khronos\Vulkan\ExplicitLayers"
if (-not (Test-Path $layerKey)) { New-Item -Path $layerKey -Force | Out-Null }
$layerJson = Join-Path $store "nv-vk64.json"
New-ItemProperty -Path $layerKey -Name "VK_LAYER_NV_optimus" -Value "$layerJson" -PropertyType String -Force | Out-Null
New-ItemProperty -Path $layerKey -Name "VK_LAYER_NV_present" -Value "$layerJson" -PropertyType String -Force | Out-Null
Write-Log "  显式层已写入"

Write-Log ""
Write-Log "=== 3. 验证 ==="
& "C:\Windows\System32\vulkaninfo.exe" --summary 2>&1 | Select-String -Pattern "deviceName|driverName|apiVersion" | Select-Object -First 8
Write-Log ""
Write-Log "完成。"

