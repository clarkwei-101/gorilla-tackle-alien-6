#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GTA6 PC 移植版 —— 崩溃诊断与日志收集

作用:
  1. 扫描 leonida 运行时的日志, 提取已知的故障特征并给出中文解读
  2. 打包成一个 zip, 便于用户回传问题
  3. 不上传任何数据 —— 只在本地生成

用法:
    py -3 diagnose.py            # 分析最新日志并打印报告
    py -3 diagnose.py --bundle   # 额外生成一个可回传的 zip
"""

import argparse
import os
import re
import sys
import zipfile
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "logs"
CACHE_DIR = Path(r"F:\GTA6\CACHE\Leonida\d3d12")
RUNTIME_DIR = Path(r"F:\GTA6\PLA\移植启动器整合版v0.2.2\GAMER520\02-mandy\d3d12")

# 游戏日志实际在几个地方, 一个一个找:
#   Larp      F:\GTA6\Larp\Larp\logs\play.log (游戏退出后合并成这个)
#   Leonida   %LOCALAPPDATA%\Leonida\logs
#   启动器    F:\GTA6\GTA6-PC\logs (旧的 Python 启动器留下的)
LOG_DIRS = [
    Path(r"F:\GTA6\Larp\Larp\logs"),
    Path(os.environ.get("LOCALAPPDATA", "")) / "Leonida" / "logs",
    LOG_DIR,
]
# 各处的日志文件名不一样
LOG_PATTERNS = ("play.log", "play.log.err", "game-*.log", "run-*.log", "*.log")


# ---------------------------------------------------------------- 故障特征库
# 每条: (正则, 严重级别, 中文解读, 建议动作)
SIGNATURES = [
    # ---- 致命
    (r"device removed|DXGI_ERROR_DEVICE_REMOVED|0x887A0005",
     "致命", "显卡设备丢失 —— 驱动重置或显存耗尽",
     "把渲染分辨率降一档 (如 720p -> 540p); 检查显存占用; 关闭其他占用显存的程序"),
    (r"DXGI_ERROR_OUT_OF_MEMORY|0x887A0005|E_OUTOFMEMORY",
     "致命", "显存不足",
     "降渲染分辨率; 关闭后台占用显存的程序 (浏览器硬件加速/录屏); 确保显存 ≥ 6GB"),
    (r"0x8007000E|E_OUTOFMEMORY.*shared|shared GPU memory",
     "致命", "共享显存被占满 —— 内存不足的典型症状",
     "在启动器里把『共享显存』调小或关闭; 关闭占内存的后台程序; 建议升级到 32GB 内存"),
    (r"STATUS_STACK_BUFFER_OVERRUN|0xC0000409|STATUS_FAIL_FAST_EXCEPTION",
     "致命", "运行时崩溃 (快速失败)",
     "通常是 shader 或 pipeline 缺失; 重新执行一次『启动前预编译』; 更新显卡驱动"),
    (r"STATUS_ACCESS_VIOLATION|0xC0000005",
     "致命", "内存访问违例",
     "重新预编译 shader; 若持续出现, 清理缓存目录后重建"),
    (r"STATUS_ILLEGAL_INSTRUCTION|0xC000001D",
     "警告", "非法指令 —— 常由 RDNA2 GPU 指令在 NVIDIA 上执行引起",
     "属正常现象 (运行时用 try/catch 捕获并继续), 通常无害; 若伴随画面异常请重开游戏"),
    (r"STATUS_INTEGER_DIVIDE_BY_ZERO|0xC0000094",
     "警告", "整数除零", "通常被运行时捕获, 无害"),

    # ---- 画面
    (r"missing depth SRV|LEONIDA_AMBIENT",
     "画面", "间接光估算未运行 —— 室内会偏暗/发黑",
     "确认 LEONIDA_AMBIENT 相关开关已开启 (启动器默认已开)"),
    (r"HERO LEAD|clothes broken",
     "画面", "纹理回写缺失 —— 衣服/脸部颜色错乱",
     "确认 LEONIDA_COPY_BACK=1"),
    (r"UPLOAD OVER HOST WRITE",
     "画面", "纹理上传与 GPU 写入竞争 —— 脸部噪点",
     "确认 LEONIDA_UPLOAD_GUARD=1"),
    # 注意: "refused=0" 是"一个都没拒绝"的意思, 所以这里不能光找 refused
    # 这个词, 要找"真的拒绝了几个"。
    (r"refused[ =:]*([1-9]\d*)",
     "画面", "部分 shader 翻译失败 —— 该效果缺失 (可能有黑块)",
     "运行一次完整预编译; 若仍存在, 该效果在 NVIDIA 上暂不支持"),
    (r"refused pipeline|refused program",
     "画面", "部分 shader 翻译失败 —— 该效果缺失 (可能有黑块)",
     "运行一次完整预编译; 若仍存在, 该效果在 NVIDIA 上暂不支持"),
    (r"black|blank screen",
     "画面", "可能的黑屏迹象",
     "确认 LEONIDA_COMPOSE=1 (Series S 界面平面合成); 尝试切换上采样开关"),

    # ---- 性能
    (r"frame time|median frame|slow",
     "性能", "帧率偏低", "降一档画质; 关闭帧生成以外的额外开销; 确认显卡未被其他程序占用"),
    (r"pipeline.*wait|PIPELINE_WAIT",
     "性能", "等待 pipeline 编译导致的卡顿",
     "启动器的『启动前预编译』保持开启; 首次进入新场景仍会有短暂卡顿 (属正常)"),
    (r"shader.*compil|compiling",
     "性能", "正在编译 shader —— 造成短暂卡顿",
     "属正常现象, 预编译后不会再出现"),

    # ---- FSR 3 帧生成 (本移植修好的一项)
    (r"did not make the swap chain.*code=6",
     "帧生成", "FSR 3 帧生成没能拿到交换链 (code 6 = 参数无效)",
     "运行的显卡驱动提供的 FidelityFX 版本与运行时请求的不一致; 重新运行一次『启动前预编译』, "
     "或检查 amd_fidelityfx_*.dll 是否被别的程序换过"),
    (r"its context was not made",
     "帧生成", "FSR 3 帧生成的上下文没能建立",
     "多见于显存不足或驱动版本过旧; 降一档渲染分辨率; 更新显卡驱动"),
    (r"neither an upscale nor a G-buffer pass has handed over",
     "帧生成", "帧生成没有拿到深度与运动矢量",
     "标题在用自身上采样器; 需要 LEONIDA_FSR_UPSCALER=1 让标题走 FidelityFX 上采样"),
]


def analyze(log_text: str) -> list:
    """分析日志, 返回命中的故障列表"""
    hits = []
    for pat, level, meaning, action in SIGNATURES:
        matches = list(re.finditer(pat, log_text, re.IGNORECASE))
        if not matches:
            continue
        # 运行时自己写的"建议"不是真的故障: 它在描述一个问题、让人去修,
        # 而不是说这个问题发生了。这类行不计入命中数。
        real = [m for m in matches if not _is_advisory(log_text, m)]
        if not real:
            continue
        m = real[0]
        start = max(0, m.start() - 60)
        ctx = log_text[start:m.end() + 60].replace("\n", " ").strip()
        # 命中次数: 有一类的正则是"refused[ =:]*([1-9]\d*)", 它带一个捕获组,
        # 那是"拒绝了几个", 不是"出现了几次"。
        count = len(real)
        if m.lastindex:
            try:
                count = max(int(m.group(1)), 1)
            except (ValueError, IndexError):
                count = len(real)
        hits.append({
            "level": level, "meaning": meaning, "action": action,
            "count": count, "context": ctx
        })
    return hits


# 运行时提建议时用的词。这几行说的是"去修一下", 不是"已经坏了"。
_ADVISORY_MARKERS = (
    "[advisor]", "请在管理员", "建议", "recommended", "please run",
    "may cause", "可能导致", "run once", "fix once",
)


def _is_advisory(text: str, match) -> bool:
    """这个命中是不是只是运行时在提建议, 而不是真的出了故障"""
    # 看命中所在的那一行 (日志都是一行一条)
    line_start = text.rfind("\n", 0, match.start()) + 1
    line_end = text.find("\n", match.end())
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end]
    return any(marker in line for marker in _ADVISORY_MARKERS)


def all_logs() -> list[Path]:
    """所有找到的日志文件, 新的在前"""
    found: list[Path] = []
    seen: set[Path] = set()
    for d in LOG_DIRS:
        if not d or not d.exists():
            continue
        for pattern in LOG_PATTERNS:
            for p in d.glob(pattern):
                if p.is_file() and p not in seen:
                    seen.add(p)
                    found.append(p)
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)


def latest_log() -> Path | None:
    """找最新的游戏日志 (Larp 的 play.log、Leonida 的 run-*.log、启动器转存的 game-*.log 都算)"""
    logs = all_logs()
    if not logs:
        return None
    return logs[0]


def print_report(log_path: Path, text: str) -> None:
    """打印中文诊断报告"""
    print("=" * 72)
    print(f"GTA6 PC 移植版 · 运行诊断报告")
    print(f"日志文件: {log_path}")
    print(f"分析时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 72)

    # 关键指标抽取
    fps = re.findall(r"([\d.]+)\s*(?:fps|frames a second|frames/s)", text, re.IGNORECASE)
    frame_ms = re.findall(r"(?:median|mean)\s+frame\s+([\d.]+)\s*ms", text, re.IGNORECASE)
    gpu_pct = re.findall(r"(?:card|GPU)[^0-9]{0,12}(\d{1,3})\s*%", text, re.IGNORECASE)

    print("\n【关键指标】")
    if fps:
        vals = [float(x) for x in fps[-8:] if _is_num(x)]
        if vals:
            print(f"  帧率采样: {', '.join(str(v) for v in vals)}")
    if frame_ms:
        print(f"  帧耗时:   {', '.join(frame_ms[-6:])} ms")
    if gpu_pct:
        print(f"  GPU 占用: {', '.join(gpu_pct[-4:])}%")
    if not (fps or frame_ms or gpu_pct):
        print("  (日志中未找到性能采样 —— 可能尚未进入游戏场景)")

    hits = analyze(text)
    print("\n【问题检测】")
    if not hits:
        print("  ✓ 未检测到已知故障特征")
    else:
        order = {"致命": 0, "警告": 1, "帧生成": 2, "画面": 3, "性能": 4}
        hits.sort(key=lambda h: order.get(h["level"], 9))
        for h in hits:
            icon = {"致命": "✗", "警告": "!", "帧生成": "◆", "画面": "◇", "性能": "△"}.get(h["level"], "·")
            print(f"\n  {icon} [{h['level']}] {h['meaning']}  (命中 {h['count']} 次)")
            print(f"      建议: {h['action']}")
            if h["context"]:
                print(f"      上下文: ...{h['context'][:160]}...")

    # 崩溃标志
    print("\n【崩溃检查】")
    crash_markers = [
        ("device removed", "设备丢失"),
        ("STATUS_ACCESS_VIOLATION", "内存访问违例"),
        ("STATUS_STACK_BUFFER_OVERRUN", "快速失败"),
        ("0x8007000E", "共享显存耗尽"),
        ("abnormal|致命错误|fatal", "致命错误"),
    ]
    found = False
    for pat, name in crash_markers:
        if re.search(pat, text, re.IGNORECASE):
            print(f"  ✗ 检测到: {name}")
            found = True
    if not found:
        print("  ✓ 未检测到崩溃标志")

    print("\n" + "=" * 72)


def _is_num(s: str) -> bool:
    try:
        float(s)
        return True
    except Exception:
        return False


def make_bundle(out_path: Path) -> Path:
    """打包日志与配置成一个 zip (本地生成, 不上传)"""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_path = out_path or (ROOT / f"GTA6-diagnose-{stamp}.zip")
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        # 启动器日志
        if (LOG_DIR / "launcher.log").exists():
            z.write(LOG_DIR / "launcher.log", "launcher.log")
        # 游戏日志 (最近 8 个, 从所有地方找)
        for p in all_logs()[:8]:
            # 放进 zip 时带上来源目录名, 免得两个 play.log 撞名
            tag = {Path(r"F:\GTA6\Larp\Larp\logs"): "larp",
                   Path(os.environ.get("LOCALAPPDATA", "")) / "Leonida" / "logs": "leonida",
                   LOG_DIR: "launcher"}.get(p.parent, p.parent.name)
            z.write(p, f"{tag}/{p.name}")
        # 设置
        cfg = ROOT / "config" / "settings.json"
        if cfg.exists():
            z.write(cfg, "settings.json")
        # 游戏的画面设置 (分档的结果都在这里)
        game_settings = Path(r"F:\GTA6\Larp\Larp\data\7952987A\settings.ini")
        if game_settings.exists():
            z.write(game_settings, "larp/settings.ini")
        # 运行时日志 (最近 3 个)
        rt_logs = Path(os.environ.get("LOCALAPPDATA", "")) / "Leonida" / "logs"
        if rt_logs.exists():
            for p in sorted(rt_logs.glob("*"), key=lambda x: x.stat().st_mtime, reverse=True)[:3]:
                z.write(p, f"leonida/{p.name}")
        # 硬件信息 (不含任何游戏数据)
        try:
            sys.path.insert(0, str(ROOT / "launcher"))
            import hwprofile
            gpu = hwprofile.detect_gpu()
            si = hwprofile.detect_system(gpu)
            info = (
                f"GPU: {si.gpu.name}\n显存: {si.gpu.vram_mb} MB\n"
                f"驱动: {si.gpu.driver_version}\nCPU: {si.cpu_name}\n"
                f"内存: {si.ram_gb} GB\n系统: Windows {si.windows_build}\n"
                f"显示: {si.monitor_width}x{si.monitor_height}@{si.monitor_refresh}Hz\n"
                f"AVX2: {si.cpu_has_avx2}\nResizable BAR: {si.has_resizable_bar}\n"
            )
            z.writestr("hardware.txt", info)
        except Exception:
            pass
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description="GTA6 PC 移植版 诊断工具")
    ap.add_argument("--bundle", action="store_true", help="生成可回传的问题包 (zip)")
    ap.add_argument("--log", help="指定要分析的日志文件")
    args = ap.parse_args()

    if args.log:
        log_path = Path(args.log)
    else:
        log_path = latest_log()
    if not log_path or not log_path.exists():
        print("没有找到日志文件。请先运行一次游戏, 或用 --log 指定路径。")
        return 1

    text = log_path.read_text(encoding="utf-8", errors="replace")
    print_report(log_path, text)

    if args.bundle:
        out = make_bundle(ROOT / f"GTA6-diagnose-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip")
        print(f"\n问题包已生成: {out}")
        print("提示: 该 zip 只含日志与硬件信息, 不含任何游戏文件, 可安全回传。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
