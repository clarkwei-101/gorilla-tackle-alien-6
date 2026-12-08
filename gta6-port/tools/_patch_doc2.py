import io

path = r"F:\GTA6\GTA6-PC\使用说明.md"
with io.open(path, "r", encoding="utf-8-sig") as fh:
    text = fh.read()

old = """**Q: 还是卡在女主站着的画面?**
A: 现在应该不会了 —— 开场两道门都处理了。
先看日志确认:

```powershell
Select-String "F:\\GTA6\\Larp\\Larp\\logs\\play.log.err" -Pattern "Bink movies are skipped|mouse camera|input script"
```

三行都要在。如果缺 `input script` 那行, 说明 `input.txt` 没被读到。
如果还有别的 Bink 片段卡住, 把 `run-tuned.ps1` 里
`$env:LARP_SKIP_INTRO = '1'` 改成 `'all'` (代价: 菜单背景变黑)。
"""

new = """**Q: 还是卡在女主 / GET CASH NOW 画面?**
A: 那个画面是**开场 Bink 电影的最后一帧**, 不是菜单。根因是
`LARP_SKIP_INTRO=1` 会让 `BinkWait` 返回 0 (Bink API 里 0 = "这帧还没到"),
游戏自己的"电影播完了吗"检查永远不成立。
现在 `run-tuned.ps1` 里是 `$env:LARP_SKIP_INTRO = '0'` —— **让它正常播完约 15 秒**。

**不要改回 `'1'`。** (除非用打过补丁的 larp.exe, 那时跳过才是正确的。)

先看日志确认:

```powershell
Select-String "F:\\GTA6\\Larp\\Larp\\logs\\play.log.err" -Pattern "input script"
```

要看到 `steps=32`。**如果看到 `refused, none is played`**, 说明 `input.txt`
开头有 UTF-8 BOM, 整份脚本作废了 (启动器会自动修, 但日志会留证据)。

再确认真的进了游戏 (唯一可靠的办法):

```powershell
py -3 F:\\GTA6\\GTA6-PC\\tools\\probe_state.py
```

要看到 `LOCAL_PLAYER` 不是 0, 且 `CAMERA ... -> GAMEPLAY`。
"""

assert old in text, "old block not found"
text = text.replace(old, new)
with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
    fh.write(text)
print("FAQ updated")
