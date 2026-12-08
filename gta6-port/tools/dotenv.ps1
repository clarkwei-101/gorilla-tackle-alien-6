# GTA6 PC 移植 —— 按显卡分档的运行环境
#
# dotenv.ps1 是上游那套已验证的组合 (Series X + 标题自身上采样器)。那是"稳定但没有帧生成"的档:
# 标题的自身时域上采样器不交出深度与运动矢量, 所以帧生成没有输入, 也就一帧都生不出来。
#
# 帧生成要的东西来自标题的 FidelityFX 上采样器 (它的 upscale 那一次 ffxDispatch 会带上深度、
# 运动矢量和抖动)。所以要让标题走 FidelityFX 上采样, 而不是它自己的:
#   LEONIDA_FSR_UPSCALER=1   标题在所有主机档位上都用 FidelityFX 上采样 (Series X 本来用自己的)
#   LEONIDA_OWN_UPSCALER=1   标题永远用自己的上采样器 (会压过上面那个, 两者不能同时开)
#
# 显卡分档 (gpu-profile.ps1 按显卡给出):
#   RTX 40 高端 (4070+) / RTX 50 : DLSS 上采样 + DLSS-G 帧生成 (原生, 不需要 FidelityFX)
#   RTX 40 低端 (4060/4050)      : DLSS 上采样 + FSR 3 帧生成  <- 本机
#   RTX 30 / RTX 20              : DLSS 上采样 + FSR 3 帧生成
#   AMD RDNA2/3/4               : FSR 3 上采样 + FSR 3 帧生成 (wave64 模拟)
#
# 用法: & "F:\GTA6\GTA6-PC\tools\dotenv.ps1"   之后 & "$LeonidaRoot\target\diag\leonida.exe" run ...

$LeonidaRoot = "F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy\d3d12"
$GameDir     = "F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK"
$CacheRoot   = "F:\GTA6\CACHE\Leonida\d3d12"
$LogDir      = "F:\GTA6\GTA6-PC\logs"

# ---- 运行时路径 ----
$env:LEONIDA_GAME_DIR       = $GameDir
$env:LEONIDA_CACHE_DIR      = "$CacheRoot\cache-2"
$env:LEONIDA_DATA_DIR       = "$CacheRoot\data"
$env:LEONIDA_LOG_DIR        = $LogDir
$env:LEONIDA_DLSS_DIR       = "$LeonidaRoot\nvidia-sdk\DLSS\lib\Windows_x86_64\rel"
$env:LEONIDA_STREAMLINE_DIR = "$LeonidaRoot\nvidia-sdk\Streamline\bin\x64"
$env:LEONIDA_FIDELITYFX_DIR = "$LeonidaRoot\amd-sdk\FidelityFX\bin"

# ---- 崩溃修复（本移植新增）----
# 运行时在异常处理器里自动跳过标题的开发者断言陷阱 (int3),
# 见 leonida-loader\src\crash.rs 的 disarm_assert。
$env:LEONIDA_SKIP_ASSERTS = "1"
# 同样默认关掉标题的看门狗 (长加载/驱动编译不会被当作崩溃杀掉)
$env:LEONIDA_NO_WATCHDOG = "1"
# 导航网格的两级哈希表: 空的关卡列表也要建出桶来, 否则查找会读到空指针
# 见 leonida-loader\src\vipatch.rs 的 NAV_MESH_SENTINEL。
$env:LEONIDA_VIPATCH_NAV_MESH_SENTINEL = "1"

# ---- 主机档位：Series X（世界场景必须用 Series X，Series S 只到加载画面）----
# 输出 2560x1440 + 原生渲染 (比例 1.0) + 标题自己的上采样器。
#
# 这是上游唯一在 Series X 1440p 上验证过的配方 (scripts\play-X-1440p.ps1):
#   -SeriesX -Resolution 1440 → LEONIDA_OUTPUT=2560x1440
#                                   LEONIDA_RENDER_SCALE=1.0
#                                   LEONIDA_OWN_UPSCALER=1
#
# 【不要】把渲染比例压到 0.6667/0.6/0.5 ——
# 上游 docs\findings.md L895-901: 标题自己的上采样器是为 1280x720→1920x1080
# 做的, 1440p 输出配 960 行渲染, 后面读那个尺寸的 pass 会找到"没人写过的
# 标题内存" → 全黑只剩 HUD。
$env:LEONIDA_OUTPUT          = "2560x1440"
$env:LEONIDA_RENDER_SCALE    = "1.0"
# 动态分辨率下限: 关掉。标题自己的动态分辨率 (LEONIDA_RENDER_SCALE_MIN) 会
# 让渲染尺寸在几档之间跳, 后面按固定尺寸读那份内存的 pass 就会读到黑。
# 上游 play-X-1080-1440p.ps1 用 -Lowest 1080 是"标题自己降", 不是我们强压。
Remove-Item Env:LEONIDA_RENDER_SCALE_MIN -ErrorAction SilentlyContinue
# LEONIDA_OWN_UPSCALER 由 gpu-profile.ps1 决定, 但上一次会话残留的这个变量
# 会压过 gpu-profile.ps1 的设置, 所以先清掉。
# (运行时认的是"设了且不是 0", 空字符串也算设了, 会把 FSR 上采样器压过去。)
Remove-Item Env:LEONIDA_OWN_UPSCALER -ErrorAction SilentlyContinue
# 同理清掉上一轮留下的黑世界路径:
#   "Series X with DLSS: experimental, the world is not lit on this path
#    yet (the world is black with the HUD over it, 2026-11-27)."
#   "with the stretch the world is black as with DLSS (d155)"
Remove-Item Env:LEONIDA_UPSCALE      -ErrorAction SilentlyContinue
Remove-Item Env:LEONIDA_FSR_UPSCALER -ErrorAction SilentlyContinue
# 主机档位写死在环境里 (命令行的 --console 也会给一份): 防止上一次会话残留的
# series-s 混进来 —— Series S 只能到加载画面, 世界场景会黑屏。
$env:LEONIDA_CONSOLE          = "series-x"

# ---- 显卡分档（gpu-profile.ps1 覆盖下面这些）----
# 默认档: 本机 (i5-12600KF / RTX 4060 8GB / 16GB RAM / 2560x1440)
#   DLSS 上采样 (质量档) + FSR 3 帧生成 2X
#   标题走 FidelityFX 上采样器, 好让帧生成拿到深度与运动矢量
& "F:\GTA6\GTA6-PC\tools\gpu-profile.ps1" | Out-Null

# 帧生成时的基础帧率上限 (帧生成把这一条变成两倍画面)
$env:LEONIDA_FG_LIMIT_FPS = "28"

# ---- 上游 $settings 原样 (已验证的稳定性/速度组合) ----
$env:LEONIDA_TEXTURE_NO_WAIT = "0"; $env:LEONIDA_RELAY = "2"; $env:LEONIDA_CARD_STEPS = "2"
$env:LEONIDA_WIDE_BACK = "1"; $env:LEONIDA_CARD_REHASH_RUNS = "1"
$env:LEONIDA_JOIN_COPIES = "1"; $env:LEONIDA_INDIRECT_WINDOW = "1"; $env:LEONIDA_RELAY_COPY = "1"
$env:LEONIDA_FETCH_CHECK = "1"
$env:LEONIDA_INDIRECT_BATCH = "4"; $env:LEONIDA_MAP_THREADS = "1"; $env:LEONIDA_TITLE_PRIORITIES = "0"
$env:LEONIDA_PORT_GUARD = "1"
$env:LEONIDA_CARD_AWAKE = "0"
$env:LEONIDA_STORE_BESIDE = "1"
$env:LEONIDA_ALIAS_DIRECT = "1"
$env:LEONIDA_PAIRED_FOR = "ae0deeafe219c15c,407eca669212d400,18d957e62926ed3e,5e3dd99e0f067aee,57f1b81de55c2842,02384a60fda6f2d0,339d476c267c03c7,39998898c90889b2,c042a10ed3428758,c85cb6bc1cd8e2ad,c80d02ddc38ef279,be6ce5d849d51127,922e1d0ee1e19a85,1f1fbd86759b3da2,0ffd3b911e35e7d0,71883e40620a567a,3c9d23fa83d63d43,4031c6c05fa7ec48,bc76c37f9fa3672b,0a5ecfee6b79e13b,d3e5b737ea7cc150,55d2bce91ec9abcc,f8f712930c606707,40bc5fd052acfdf4,294e7cdd91ebd1f1,b7953a05b189dfc1,a53a7977fe762268,be14e72d86362031,0a5d4f9047b3dce4,8dd8d739047fe557,12b0005a30bc18a9,2620618869072a85,eb9a057a81d18c42,89ed0b981f99573c,b2711644ca5566cc,0903802745985664,ce2378e5e8711aad,136986812880cead,3c196d81eca7ff15,acf14a70f37fb012,f79824724d8e2daf,f0aa2b1e79275592,c4183d3cbee28e8e,2e92491c2ae5472b"
$env:LEONIDA_QUICK_FIND_WINDOWS = "1"
$env:LEONIDA_PORT_DESCRIPTORS = "1"
$env:LEONIDA_COPY_SCOPED = "1"
$env:LEONIDA_INDEX_HEAP_SPANS = "1"
$env:LEONIDA_AHEAD_SPLIT = "1"
$env:LEONIDA_SHOW_AFTER = "1"; $env:LEONIDA_AMBIENT = "0.8"; $env:LEONIDA_AMBIENT_MOST = "2"; $env:LEONIDA_D3D12_DRED = "faults"
$env:LEONIDA_THIN = "1"; $env:LEONIDA_JOIN_PARTS = "8"; $env:LEONIDA_UPLOAD_AHEAD = "1"
$env:LEONIDA_THIN_THREADS = "6"
$env:LEONIDA_TEXTURE_HASH_BACKOFF = "1"
$env:LEONIDA_AMBIENT_AIR = "1.5"; $env:LEONIDA_NAN_SCRUB = "1"
$env:LEONIDA_REFLECT_MOST = "0.5"
$env:LEONIDA_AMBIENT_ALPHA = "4"
$env:LEONIDA_STATIC_SAMPLERS_LINEAR = "PS_Composite"
$env:LEONIDA_EARLY_DEPTH = "1"
$env:LEONIDA_PLACED_TITLE = "1"
$env:LEONIDA_PIPELINE_WAIT_MS = "10000"
$env:LEONIDA_DYNAMIC_SLOTS = "524288"
$env:LEONIDA_CARD_BUFFERS_MIN_MB = "1"; $env:LEONIDA_CARD_BUFFERS_MIN_KB = "64"; $env:LEONIDA_CARD_BUFFERS_MB = "1536"
$env:LEONIDA_FILL_TITLE = "1"
$env:LEONIDA_WC_NO_BACK = "1"
$env:LEONIDA_MEMORY_MAP = "0"
$env:LEONIDA_SECTION_MB = "16"

# ---- 上游的默认跳过管线 (rt_off_hashes.txt + 水体 + 头发阴影) ----
#
# 注意: rt_off_hashes.txt 里有 1034 个哈希, 上游只在明确要跳过光追解析时才用它们
# (scripts\play-nvidia.ps1: "if ($env:LEONIDA_SKIP_RT_RESOLVE -eq '1' ...)")。
# 无条件全跳过会让一千多个 pipeline 做不出来 (渲染直接少一大片, 开场动画停在黑屏)。
# 所以这里只在 LEONIDA_SKIP_RT_RESOLVE=1 时才用那份长表。
$RtOff = Join-Path $LeonidaRoot "scripts\rt_off_hashes.txt"
$skip = @()
if ($env:LEONIDA_SKIP_RT_RESOLVE -eq "1" -and (Test-Path $RtOff)) {
    $skip += (Get-Content $RtOff -Raw).Trim()
}
# 水体的 CS_TransmissionVolumetrics 家族 (paired 形式在 1440p + scale 1.0 下会留一条块带)
$skip += "6f225b641c5b0708"
# 头发的阴影遮罩 (LEONIDA_HAIR_SHADOW_MASKS=0 时才丢)
if ($env:LEONIDA_HAIR_SHADOW_MASKS -eq "0") { $skip += "2889c21328c69e58", "888af37a584acf98" }
$env:LEONIDA_SKIP_PIPELINES = ($skip | Where-Object { $_ }) -join ","

# ---- 显存 / 内存 (8GB 显卡) ----
$env:LEONIDA_LEVELS_ON_DEMAND = "1"   # 省约 3.1GB 显存
$env:LEONIDA_WINDOWS_BAR_MB    = "1024"
$env:LEONIDA_PIPELINE_BOOK     = "1"

# ---- 画面修复 (上游默认开着) ----
$env:LEONIDA_BVH_MISS      = "1"   # 所有光线未命中 -> 由环境光估算补上
$env:LEONIDA_RT_RESOLVE    = "1"
$env:LEONIDA_ACTIVATE_RAYS = "1"
$env:LEONIDA_SAMPLE_MASK   = "1"
$env:LEONIDA_LDS_BOUNDS    = "1"
$env:LEONIDA_CVT_SATURATE  = "1"
$env:LEONIDA_DIV_FIXUP_ZERO_FIRST = "1"
$env:LEONIDA_LSHL_ADD_SCC  = "1"
$env:LEONIDA_PAD_QUICK     = "1"
$env:LEONIDA_HEAP_RECHECK_EVERY = "300"

# ---- 游戏步长 / 菜单 ----
$env:LEONIDA_SIM_MAX_STEP_MS = "100"
$env:LEONIDA_MENU            = "1"
$env:LEONIDA_PANEL           = "1"
