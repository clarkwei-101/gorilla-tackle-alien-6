"""Checks every key in the game's settings.ini against the values the runtime
accepts.

The runtime reads settings.ini and IGNORES a value it does not know, with a
warning in the log. A warning is easy to miss and a setting that is quietly
dropped is a setting that does nothing - which looks like the runtime not
working. So this checks the file against the runtime's own table of values
before a run, and says which keys would be dropped.

    py -3 check_settings.py [path to settings.ini]
"""

import re
import sys
from pathlib import Path

SRC = Path(r"F:\GTA6\CACHE\_dl\larp-src\larp-main")

# The values the runtime's own tables list for each key. The tables are in
# the source: crates/larp-hle/src/settings.rs holds the title's settings
# block (untested(...)), crates/larp-game/src/settings.rs the layer's own.
# QUALITY and SWITCH are the shared lists.
QUALITY = ["default", "low", "medium", "high", "ultra"]
SWITCH = ["default", "off", "on"]

LAYER_VALUES = {
    "language": ["default", "en", "de", "fr", "es", "pl", "pt-BR", "tr",
                 "zh-CN", "zh-TW", "auto"],
    "resolution": ["default", "3840x2160", "3440x1440", "2560x1440",
                   "1920x1080", "1664x936", "1280x720"],
    "frame_rate": ["default", "30", "40", "60"],
    "upscaler": ["default", "off", "dlss", "fsr", "dittosr"],
    "upscaler_mode": ["default", "native", "ultra quality", "quality",
                      "balanced", "performance", "ultra performance"],
    "upscaler_sharpening": ["default", "off"] + [str(round(0.1 * i, 1))
                                                 for i in range(1, 10)],
    "hud_placement": ["default", "centered", "screen edges"],
    "hud_scale": ["default", "50%", "75%", "100%", "125%", "150%"],
    "exposure": ["default"] + [f"{v:+.2f}".rstrip("0").rstrip(".") for v in
                               (-2.0, -1.5, -1.0, -0.75, -0.5, -0.25, 0.0,
                                0.25, 0.5, 0.75, 1.0, 1.5, 2.0)],
    "frame_generation": ["default", "off", "2x", "3x", "4x"],
    "frame_generator": ["default", "dlss", "fsr", "mvfg", "ditto"],
    "reflex": ["default", "off", "on", "boost"],
    "texture_detail": ["default", "full", "1 level down", "2 levels down"],
    "nvapi_cvv": ["default", "off", "on"],
    "first_person": ["default", "off", "on"],
    "scaling_mode": ["default", "1/1", "1/2", "2/3", "3/4", "4/5", "5/6",
                     "7/8", "9/10", "11/12", "14/15", "29/30"],
    "taa": ["default", "0", "1", "2"],
    "motion_blur": ["default", "off", "on"],
    "motion_blur_limit": ["default", "4", "8", "12", "16", "24", "32"],
    "motion_blur_scale": ["default", "0.25", "0.5", "0.75", "1", "1.5", "2"],
    "gamma": ["default"] + [str(i) for i in range(0, 31)],
    "sync_interval": ["default", "1", "2", "3", "4"],
    "desired_fps": ["default", "30", "40", "60"],
}

# The title's own settings block: key -> the values its table lists. The
# tables are read from the source, so the list here does not go stale.
def title_values():
    vals = {}
    # The tables live in the layer's own settings module.
    text = (SRC / "crates" / "larp-game" / "src" / "settings.rs").read_text(
        encoding="utf-8", errors="replace")
    # untested("key", "Label", "About", offset, Kind, values, When)
    for m in re.finditer(
            r'untested\(\s*"([^"]+)"\s*,.*?,\s*(?:&\[[^\]]*\]|QUALITY|SWITCH)\s*,\s*When::',
            text, re.S):
        key, body = m.group(1), m.group(0)
        names = re.findall(r'c\(\s*"([^"]*)"', body)
        if not names:
            if "QUALITY" in body:
                names = list(QUALITY)
            elif "SWITCH" in body:
                names = list(SWITCH)
        vals[key] = names
    return vals


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1
                else r"F:\GTA6\Larp\Larp\data\7952987A\settings.ini")
    title = title_values()

    bad, ok, unknown = [], 0, []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split(";")[0].strip()
        if not line or "=" not in line:
            continue
        key, value = (p.strip() for p in line.split("=", 1))
        key = key.lower()

        if key in LAYER_VALUES:
            allowed = LAYER_VALUES[key]
        elif key in title:
            allowed = title[key]
        else:
            unknown.append(key)
            continue

        # "default" always means the title's own value, so it is legal for
        # every key whatever the key's own list says.
        if value == "default" or value in allowed:
            ok += 1
        else:
            bad.append((key, value, allowed))

    print(f"checked {path}")
    print(f"  accepted : {ok}")
    print(f"  REJECTED : {len(bad)}")
    for key, value, allowed in bad:
        print(f"    {key} = {value}   -> not one of {allowed}")
    if unknown:
        print(f"  not in the runtime's tables ({len(unknown)}): {unknown}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
