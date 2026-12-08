import io

path = r"F:\GTA6\GTA6-PC\使用说明.md"
with io.open(path, "r", encoding="utf-8-sig") as fh:
    lines = fh.readlines()

new_block = """**3.「卡在女主画面 / GET CASH NOW 画面」—— 已彻底解决 (2026-12-07)。**

**你看到的"举着枪的女主 + 霓虹夕阳 + GET CASH NOW 招牌"其实是
GTA6 开场 Bink 电影的最后一帧, 不是游戏菜单, 也不是过场动画。**

真正的根因是 **Larp 自己的 Bink 跳过逻辑有 bug**:

`LARP_SKIP_INTRO=1` 会把电影停在最后一帧 (`frame_num = last_frame_num = 450`),
同时让 `BinkWait` 返回 `0`。但在 Bink API 里, `BinkWait` 返回 0 的意思是
**"这一帧的时间还没到"** —— 所以游戏自己的"电影播完了吗"检查**永远不成立**,
游戏就永远卡在那一帧上。`BinkShouldSkip` 也返回 0 ("用户没要求跳过"),
两个出口全被堵死了。

> Larp 模块自己的注释写着 *"the title's own end-of-movie check ends it at once"*,
> 但代码没做到这件事。这就是 bug。

**解法: 不要跳过开场电影, 让它正常播完 (约 15 秒)。**

```powershell
$env:LARP_SKIP_INTRO = '0'    # run-tuned.ps1 里已经改好
```

已验证 (干净重启复现成功):

```
apu: audio decoder: first packet decoded process=1 frames=648 bytes=160   <- 电影真的在播
host: ... 8 draws/frame -> 11 draws/frame -> 10 draws/frame                 <- 画面变了
```

**游戏内存状态探针 (唯一可靠的判据):**

```
UI_FRONTEND_ACTIVE = 0
LOCAL_PLAYER       = 0x2626886C0      <- 玩家实体存在
CAM_DOMINANT        = 0x12E98AB00
CAM_GAMEPLAY        = 0x12E98AB00      <- 相同 -> 游戏摄像机
VERDICT: IN GAMEPLAY = True
```

自己查:

```powershell
py -3 F:\\GTA6\\GTA6-PC\\tools\\probe_state.py
```

**进游戏后, 游戏窗口必须有焦点。** larp 只在自己进程处于前台时读键盘
(`host::keys()` -> `focused()`)。切到浏览器/资源管理器去打字, 游戏里的
键盘就全死了 —— 这是"操作不了"最常见的原因。
另外**第一次请点一下游戏窗口** (左键), 让运行时捕获鼠标, 视角才跟手
(之后按 F6 随时释放光标)。

> 完整的根因分析、源码依据、验证过程见
> **`GTA6-PC\\logs\\根因修复_卡在GET_CASH画面.md`**。

**另外几个之前误判过的地方, 记下来免得再走弯路:**

| 现象 | 真相 |
|---|---|
| 窗口标题显示 `8 draws/frame` | **不是卡死**。游戏是把画面打包成命令列表批量提交的, 真实场景也只有 8-10 draws/frame。这不是判断是否进游戏的依据。 |
| `input script: refused, none is played` | **`input.txt` 开头有 UTF-8 BOM**, 整份脚本作废! 这个文件**必须用 ASCII 或不带 BOM 的 UTF-8** 写。`run-tuned.ps1` 现在会自动检测并修掉。 |
| `LARP_PROMPTS` 怎么设都是 "key caps" | 运行时只认 `auto` / `mnk` / `pad` 三个值, 没有 `kpad`。而且它永远解析成键帽样式 —— 键帽本身是能看清的, 不是问题所在。 |
| 用 Windows `SendInput` 模拟按键 | **送不进去**。larp 的输入走自己的 `gameinput` 模块, 不读 Win32 输入队列。要喂输入只能用运行时自己的 `LARP_INPUT_SCRIPT`。 |
| 加不加 `-skipToIIS` | **完全一样**。加和不加都是同一个症状, 不是原因。 |
| 截图看起来像过场动画 | **不能靠截图判断**。过场动画和真实游戏画面很像。正确做法是读游戏内存里的状态变量 (`tools\\probe_state.py`)。 |
"""

out = lines[:56] + [new_block] + lines[93:]
with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
    fh.writelines(out)
print("replaced. new length:", len(out))
