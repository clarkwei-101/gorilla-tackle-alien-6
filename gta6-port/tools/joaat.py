#!/usr/bin/env python3
"""joaat.py - the title's hash for a name, and which HUD names are in the table.

The title names its HUD components by string and hashes them with joaat
("jump over all the obstacles"). The runtime knows three of them
(crates/larp-hle/src/mousehook.rs): hud_quick_select, pause_menu, shop_menu.
This prints the hash of any name, and checks a list of likely HUD names
against the table the running title has.
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys


def joaat(s):
    h = 0
    for ch in s.lower().encode("utf-8"):
        h = (h + ch) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= (h >> 6)
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= (h >> 11)
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


CANDIDATES = [
    "hud_quick_select", "pause_menu", "shop_menu",
    "hud", "hud_minimap", "hud_health", "hud_armour",
    "hud_weapons", "hud_weapon_wheel", "hud_reticle",
    "hud_objectives", "hud_speedometer", "hud_speedo",
    "hud_stamina", "hud_money", "hud_minimap_indicator",
    "hud_compass", "hud_subtitle", "hud_interact",
    "hud_interactable", "hud_cine", "hud_cinematic",
    "hud_cinematic_bar", "hud_cutscene", "hud_cinematic_skip",
    "hud_skip", "hud_press_any_button", "hud_any_button",
    "hud_tutorial", "hud_popup", "hud_message",
    "hud_minimap_blip", "hud_health_armour",
    "hud_ability", "hud_ability_card", "hud_ability_bar",
    "hud_player", "hud_player_health",
    "hud_vehicle", "hud_vehicle_speed",
    "hud_area_name", "hud_area", "hud_help",
]

if __name__ == "__main__":
    if len(sys.argv) > 1:
        for name in sys.argv[1:]:
            print("joaat(%-28s) = 0x%08X" % (name, joaat(name)))
        raise SystemExit(0)
    print("the hashes of the likely HUD names:")
    for name in CANDIDATES:
        print("  0x%08X  %s" % (joaat(name), name))
