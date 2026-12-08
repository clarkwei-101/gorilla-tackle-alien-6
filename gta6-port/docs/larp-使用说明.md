# GTA6 PC 移植 — larp 启动器使用说明

> **状态**：技术链路已全部打通，游戏可运行至账号选择界面并能进入 3D 场景。
> 当前唯一阻塞：**需要一个可用的 Epic Games 账号**（游戏内嵌 Epic 登录界面）。

---

## 1. 为什么改用 larp

| 项目 | Darner / Leonida（旧） | **larp v1.1.6（现在）** |
|---|---|---|
| draws/frame | 2（全被丢弃） | **20 → 3000~4000**（真实 3D 场景） |
| 管线丢弃 | 全部 | **0** |
| 光线追踪 | 无 | **RT Tier 1.2 开启，三角形池 512MB** |
| 着色器翻译 | 202 个失败 | **shader-replace 全部命中** |
| DLSS | 需手动配置 | **内置自动检测** |
| 输入 | 需自研 | **内置 Raw Input 键鼠 / DualSense / 手柄** |
| 存档迁移 | — | **与 Darner/VIctory/FoxHound 完全兼容** |

larp 是 VIctory（Xbox Series → PC D3D12 兼容层）的社区增强分支，与 Darner 同源但活跃度高得多。

---

## 2. 安装位置

```
F:\GTA6\Larp\Larp\
├── bin\larp.exe              ← 核心（16MB）
├── bin\dlss\  bin\fsr\       ← DLSS / FSR 运行库
├── bin\shader-replace\       ← 85 个已编译的替换着色器
├── bin\launch.ps1            ← 官方启动脚本
├── configure.cmd / series-x.cmd / series-s.cmd
├── options.ini               ← 帧率 & 流式内存预算
├── game-dir.txt              ← 游戏路径（由 configure.cmd 写入）
├── cache\                    ← 着色器/管线缓存（1.1GB，已生成）
├── data\7952987A\            ← 存档 + settings.ini
└── logs\play.log             ← 运行日志
```

游戏目录：`F:\GTA6\GAME\GTA6.Xbox.v1.0.2.1-CYBERLEEK\GTA6.Xbox.v1.0.2.1-CYBERLEEK`

---

## 3. 启动方式

### 推荐（本机适配档位）

双击 **`F:\GTA6\GTA6-PC\启动GTA6-larp.cmd`**

等价于：

```powershell
powershell -ExecutionPolicy Bypass -File "F:\GTA6\Larp\Larp\run-tuned.ps1" `
    -Resolution 1920x1080 -UpscalerMode performance
```

> `StreamBudget` 不要传数字。留 0（默认）= 用游戏自己的流送预算 = 关卡能流送完。
> 传一个更小的数会让游戏永远进不去（见第 4 节末尾的警告）。

### 官方脚本

```powershell
# 先配置一次游戏目录
& "F:\GTA6\Larp\Larp\bin\configure.ps1" -GameDir "<游戏目录>"

# 然后启动
& "F:\GTA6\Larp\Larp\series-x.cmd"    # Series X：4K 输出
& "F:\GTA6\Larp\Larp\series-s.cmd"    # Series S：1080p 输出（8GB 卡推荐）
```

> `series-x.cmd` / `series-s.cmd` 会带 `-skipToIIS` 参数（跳过片头）。
> `run-tuned.ps1` 不带该参数时会走完整启动流程。

---

## 4. 本机硬件适配（重要）

**RTX 4060 (8GB) + 16GB 内存 + D 盘页面文件**

| 档位 | 输出分辨率 | DLSS 渲染 | 内存占用 | 实测帧率 | 结果 |
|---|---|---|---|---|---|
| 4K | 3840x2160 | 1920x1088 | **7.4 GB** | 0.5~4.6 fps | ❌ 内存耗尽被系统杀 |
| **1080p quality** | **1920x1080** | **1280x720** | **4.7~6.3 GB** | **60 fps（菜单）/ 正常（场景）** | ✅ 推荐 |
| 1080p balanced | 1920x1080 | 960x544 | ~5 GB | 60 fps | ✅ 可用，3D 场景偏糊 |

**必须避开的坑：**
- ❌ 4K 输出 → 内存 7.4GB，16GB 机器上会 OOM（进程被系统直接杀掉，日志无崩溃记录）
- ❌ **压低 `stream_budget` → 关卡永远流送不完，游戏进不去**（2026-12-08 实测，见下）
- ✅ `stream_budget = default`（用游戏自己的预算）

> ### ⚠️ 关于 `stream_budget`（这条会让游戏完全进不去）
>
> **2026-12-08 实测，RTX 4060 8GB + i5-12600KF：**
>
> | | draw call / 帧 | 画面 | HUD | 能不能玩 |
> |---|---|---|---|---|
> | `stream_budget = 1000` | **8~10** | 停在一帧过场 | 0 / 29 | ❌ 完全进不去 |
> | `stream_budget = default` | **5000~5800** | 真正的 3D 世界 | 正常 | ✅ 能走能转视角 |
>
> 压低流送预算，游戏会把游戏的 "americas" 关卡永远流送不完。
> 画面停在游戏自己的一帧上（一张全屏图，8~10 个 draw call），
> HUD 从不出现，按键也推不动它 —— 那不是"慢"，那是**根本没到**。
>
> 旧文档里「压到 1000 能省显存、保持 60 帧」那条结论量的是**主菜单**，
> 那时还没有任何东西在流送。前端不需要流送预算，**世界需要**。
>
> 显存不够的解法是降分辨率 / 降上采样档位 / 降画质，不是削流送预算。
> 8GB 卡上：1080p + `upscaler_mode = performance` + 画质 low + `stream_budget = default`。

---

## 5. 必须用管理员执行的准备步骤

### 5.1 NVIDIA shader heap（防 Device Lost）

```powershell
# 以管理员身份运行 PowerShell
& "F:\GTA6\Larp\Larp\bin\larp.exe" nv-profile --mb 1024
```

8GB 卡用 `1024`，12GB+ 用 `2048`。非管理员会报 `NvAPI_DRS_SetSetting failed (-137)`。

### 5.2 显存分配（笔记本/核显）

Windows 设置 → 系统 → 显示 → 图形 → 添加 `Larp\bin\larp.exe` → 设为「高性能」。

---

## 6. 存档迁移

Darner / VIctory / FoxHound 的存档与 larp **100% 兼容**，但必须**同时**复制 `saves` 和 `storage`：

```
F:\GTA6\CACHE\foxhound\data\7952987A\saves\      →  F:\GTA6\Larp\Larp\data\7952987A\saves\
F:\GTA6\CACHE\foxhound\data\7952987A\storage\    →  F:\GTA6\Larp\Larp\data\7952987A\storage\
```

⚠️ 只能复制 `saves` 和 `storage` 两个目录，**不要**复制 `settings.ini` 或 `temp`。
出现嵌套目录（`...\7952987A\7952987A\saves`）会导致游戏认为存档为空并覆盖。

迁移后存档版本已从 v2 自动升级到 v3（游戏成功读取并回写）。

---

## 7. 游戏内操作

| 按键 | 功能 |
|---|---|
| **F9** | 性能面板（FPS / 显存 / 管线数） |
| **F10** | 设置菜单（分辨率 / DLSS / 帧生成 / 曝光 / HDR / 语言） |
| **F7** | 第一人称视角 |
| **Alt + Enter** | 无边框全屏切换 |
| 鼠标 / 键盘 | 默认即 Raw Input，无需配置 |

游戏内嵌 **Epic Games Launcher** 登录界面会正常渲染。本机已装 Epic Launcher
（`C:\Program Files (x86)\Epic Games\Launcher`），有加密凭据但未见有效登录态。

---

## 8. 当前阻塞点

游戏已能运行到 **Epic Games Launcher 登录界面**（OCR 确认渲染出
"EPIC GAMES LAUNCHER" / "Scaling" / "Elect" / "Network" 等界面元素）。

**需要提供一个可用的 Epic Games 账号**才能继续进入游戏本体。
larp 本身是纯离线兼容层，不会也不应绕过 Epic 的账号验证。

---

## 9. 关键技术结论（供后续排查）

1. **larp 完全离线**：XUser / XStore / XNetworking 都是离线实现。
   - XUser：离线本地用户，XUID `0x900000000001`，gamertag `Player`，状态 0（已登录），非访客
   - XStore：游戏许可证有效（`is_active: true`，完整拥有），add-on 未拥有
   - XNetworking：离线，connectivity level 1，token 获取返回 `0x89245111`
2. **`-skipToIIS`** 是游戏自己的参数（title+0x2216220 处比较 `argv[1]`）
3. **管线加载进度**显示在游戏内 HUD 右上角，格式 `NNNN / 22869`（3D 场景资源数）
4. **88504 个管线已缓存在磁盘**（`pipelines: ... listed=88504 queued=88504`），二次启动会快很多
5. **`shader-replace/` 全部命中**，`RT-HOST` 光追射线查询替换生效
6. **崩溃无日志** = 被系统 OOM killer 干掉，不是 larp 崩溃；查事件日志 `Application`/`System`

---

## 10. 排错速查

| 症状 | 原因 | 解决 |
|---|---|---|
| `NvAPI_DRS_SetSetting failed (-137)` | 非管理员 | 用管理员 PowerShell 跑 `nv-profile` |
| exit `-2005270523` | GPU Device Removed | 跑 `nv-profile --mb 1024`；用 `series-s.cmd` |
| exit `-1073740791` (WaterTarget) | 显存不足 | `series-s.cmd` + 降分辨率/降上采样档位（**不要**降 `stream_budget`，那会让关卡流送不完） |
| exit `-2147483645` (+0x3e42541) | 缺 ttdb 文件 | 确认 `data\ttdb\graphics\ttdb_graphics.ttpf` = 34,411,776 字节 ✅ 本机已确认 |
| 键鼠无反应 | 着色器还没编译完 | 等进度条到 100%（游戏内 HUD 右上角） |
| 4K 下进程突然消失 | 内存 OOM | 降到 1080p + `stream_budget = 1500` |
| 日志 `window closed` | 启动时用了 `-WindowStyle Hidden` | 用 `-WindowStyle Normal` |
| 报 `no replacement shaders` | larp.exe 不在 `bin\` 下 | 放回 `Larp\bin\` |

---

## 11. 本机实测调优结果（另一个窗口的 agent 实测，与上文互补）

上文是**为什么用 larp**；以下是**在这台机器上把它调到最好**的实测数据。

### 帧时间（连续压测 4 分钟，`run-tuned.ps1`）

    帧率        60.0 fps（全程恒定）
    帧时间      median 16.7ms | p95 17.0ms | p99 17.2ms | max 17.6ms
    丢弃画面    0
    显存峰值    3319 MiB / 8188 MiB
    崩溃/黑屏   无

### 启动卡顿的根因与解法

Larp 启动时编译约 **8.8 万个管线**。默认**每个画面都要等所有管线编译完**：

    |                      | 优化前     | 优化后      |
    |----------------------|------------|-------------|
    | 最长一帧             | 790.6 ms   | **17.6 ms** |
    | p99 帧时间           | 173.8 ms   | 17.2 ms     |
    | 最低帧率             | 12.2 fps   | **60.0 fps**|

解法：`LARP_PIPELINE_WAIT_MS=4`（每帧最多等 4 毫秒）。**4ms 是实测最优**——设成 2ms 反而出现 136ms 尖峰（管线编译追不上）。

### 显存

> ⚠️ **这条结论已经作废（2026-12-08）。**
>
> 上面那句「`stream_budget` 从 6236 降到 1000，显存降 36%，帧率不变」是
> **在主菜单上量的**。进了游戏以后就不成立了：压低流送预算会让游戏的
> "americas" 关卡永远流送不完，画面停在游戏自己的一帧上（每帧 8~10 个
> draw call），HUD 从不出现，**游戏根本进不去**。
>
> 实测（RTX 4060 8GB + i5-12600KF）：
>
> | | draw call / 帧 | 显存 | 能不能玩 |
> |---|---|---|---|
> | `stream_budget = 1000` | **8~10** | 3319 MiB | ❌ 进不去 |
> | `stream_budget = default` | **5000~5800** | ~7.7 GB | ✅ 能玩 |
>
> 显存紧张要用别的办法：**降分辨率、降上采样档位、降画质**。
> 8GB 卡的推荐：`1920x1080` + `upscaler_mode = performance` + 画质 low
> + `stream_budget = default`，实测 28 fps。
>
> 另：上面那组「60.0 fps 全程恒定」同样是主菜单的数字
> （进游戏后每帧 5000+ draw call，不可能 60 fps）。

### 上采样档位的实测

| 档位 | 内部渲染 | 实测帧率 |
|---|---|---|
| `performance` | 960x544 | 60 fps（但太糊） |
| **`balanced`** | **1120x624** | **60 fps，max 17.6ms** ✅ |
| `ultra quality` | 1472x832 | **25.5 fps，p95 462ms** ❌ |

> ⚠️ **`LARP_UPSCALER_SCALE` 这个环境变量不被运行时接受**（日志会写
> `settings: LARP_UPSCALER_SCALE=quality is not a value this option takes, not used`）。
> 上采样档位只能改 `data\7952987A\settings.ini` 的 `upscaler_mode`。

### C 盘空间危机（已解决）

    C:\Users\Administrator\AppData\Local\NVIDIA\DXCache = 17.24 GB（51 个 .nvph，单个最大 4 GB）
    → C 盘只剩 3.7 GB，着色器缓存写不进去

已清理 → **C 盘 20.9 GB 空闲**。并已设置用户级缓存上限 2GB 防止再失控。
剩余的驱动级上限需要管理员：`F:\GTA6\TOOLS\系统调优-管理员运行.ps1`。

### 一键启动器

    F:\GTA6\GTA6-PC\启动GTA6.cmd

自动检测显卡/显存/内存并分档（8GB→纹理预算 1000MB / 12GB→2000MB / 16GB→3000MB）。

### 另一条运行时：leonida

`F:\GTA6\GTA6-PC\启动GTA6.cmd leonida`

Series S + 720p + **FSR 3 帧生成**（本机已验证 FidelityFX 3.1.7 通过）。
帧率不如 larp（12-21 fps），但支持真实光追和 FSR 帧生成。
