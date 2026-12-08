# gorilla tackle alien 6

**A PC port of the Xbox Series X|S title _gorilla tackle alien 6_ (internal build
`game_scarlett_master.exe` v1.0.2.1), made possible by the
[Larp](https://github.com/larpcity/larp) compatibility layer.**

---

## ⚠️ This repository contains no game files, no game code and no game assets

**Nothing from the game is in here.** No executables, no textures, no shaders, no
script, no audio, no save data, no shader or pipeline caches, and no part of the
208 GB game folder. You need your own copy of the game, which you supply
yourself; the tooling here points at it but never carries it.

This repository is not affiliated with or endorsed by the game's developer or
publisher. The names of the game and of its publisher are used only to describe
what this port targets.

---

## What this is

This is a **fork of the Larp compatibility layer** — a runtime that runs an Xbox
Series X|S title natively on Windows from files the user supplies. The upstream
source, its history and its licenses are all here; the GTA6-specific changes are
a small set of commits on top of it, plus a `gta6-port/` directory with the
launcher, the tuning and the diagnostics used to get this particular title
running on a mid-range PC.

- Upstream Larp: <https://github.com/larpcity/larp>
  (the `gamingwithhomie/larp` URL redirects there; the upstream README of the
  day is kept verbatim in [`docs/README.larp.md`](docs/README.larp.md))
- License: GPL-3.0-or-later — upstream's [`LICENSE`](LICENSE), and
  [`NOTICE`](NOTICE) for what this fork changed.
- Upstream Larp's own README says the same about its own repository: *"...no game
  files, code or assets."*

### The fork relationship

| Remote | URL |
|---|---|
| `upstream` | `https://github.com/larpcity/larp` |
| `origin` | `https://github.com/<your-username>/gorilla-tackle-alien-6` (the fork) |

The branch is `main`. Upstream's `main` is the community-enhanced fork; the
untouched original upstream is preserved on upstream's `stock-original` branch
(tag `v1c2a608-stock-original`).

## What the port changes in the runtime

Three commits on top of upstream `main`, each with its reason:

1. **`gpu: expose the draws of a frame to the runtime`** — the host already
   measures the draws per frame for its own frame line; it now publishes the last
   number it measured, so the rest of the runtime can ask "is the title drawing
   a world?".
2. **`hle: tell a real world from a cinematic frame by its draw count`** — during
   the opening cinematic the title's own state says "in play" (the front end's
   flag is 0, a local player exists, and the gameplay camera director is the
   dominant one), so anything that stops on that answer stops too early and the
   game is left on its own "GET CASH NOW" key-art frame. The draw count does not
   lie: a splash or a cinematic still is 8–10 draws a frame, a real scene is
   5000+.
3. **`gameinput: answer the title's own prompts, and stop when the player has
   the game`** — the runtime presses the title's "press any button" prompts
   itself (they have to be real buttons on a real pad, read through the title's
   own input path), and both it and the scripted input stop when the world is
   really being drawn.

## Launch flow on the target machine

The machine this was tuned on: **i5-12600KF / RTX 4060 8 GB / 16 GB RAM**.

1. Double-click **`gta6-port/启动GTA6.cmd`** (or `启动GTA6.ps1`).
   - The `.cmd` finds the PowerShell script **by its content**, not by its name:
     `cmd.exe` reads a `.bat` in the console's own code page (936 on this
     machine), so a Chinese file name written in the batch file comes out as
     mojibake and the call fails with `ershell is not recognized`.
2. The launcher reads the card (GPU model → generation → upscaler / frame
   generator / texture budget) with `gta6-port/GPU分档.ps1`, then calls
   `gta6-port/runtime/run-tuned.ps1`, which is what actually starts the runtime.
3. **Console model**: the runtime is told `--console series-s` by default
   (`gta6-port/runtime/series-s.cmd`). The title asks the host for less work that
   way and the frame is measurably shorter — measured on the i5-12600KF / RTX
   4060: **22.5 fps as Series X vs 27.5 fps as Series S at 1920×1080**. Use
   `series-x.cmd` (or `-SeriesX`) for the bigger model.

### `--stream-budget` must be left at the title's own default

`run-tuned.ps1` takes `-StreamBudget`, and **0 means "leave the title's own
budget alone"**. That is what it must be:

> Overriding it to 1000 MB starves the 20 GB `americas` level streaming. The
> title then sits on its own frame with 8–10 draw calls a frame — "playable but
> not playable" — and the world never arrives. The game never finishes loading.

## Measured performance

- **28–30 fps at 1920×1080** with **Series S** + **DLSS in performance mode**
  (the title renders at half, 960×540) + FSR frame generation 2×.
- The 1440p preset renders at two thirds (1706×960) with DLSS quality, and the
  frame there is CPU-bound (the GPU was busy 4–10 ms of a 33 ms frame), so expect
  fewer frames a second than at 1080p.
- The first start compiles ~88,600 pipelines: **about 45 s with a warm cache**,
  **up to 30 min cold**. The hold is not a dead end — input pressed during it is
  handed to the title the moment the hold ends.

### Anti-flicker settings

The fine mips of a texture have to be picked out of the render, and at
`performance` (half-size render) the mip choice jumps as the streamer works:
that is the texture flickering. The **1440p and 4K presets use DLSS `quality`
(two thirds)**, which keeps enough detail that the mip choice settles. The
1080p preset keeps `performance` because that is the frame rate it was measured
at, so on 1080p the flicker is the known trade-off.

Other anti-flicker settings in the tuned `settings.ini`
(`gta6-port/runtime/data/7952987A/settings.ini`): `texture_detail = 1 level
down` (one level off the nearest textures' memory on the card), `texture_quality
= medium`, and `taa` left at the title's default.

## Layout

```
.
├── crates/, apps/, shaders/      # the Larp runtime (upstream, with our patches)
├── docs/
│   └── README.larp.md            # upstream's README, verbatim
├── gta6-port/                    # everything that is ours
│   ├── 启动GTA6.cmd / .ps1       # the one-click launcher
│   ├── GPU分档.ps1               # card → profile (upscaler, frame gen, budget)
│   ├── runtime/
│   │   ├── run-tuned.ps1         # starts the runtime with this machine's settings
│   │   ├── series-s.cmd / series-x.cmd
│   │   ├── input.txt             # the scripted input (real Xbox buttons)
│   │   └── data/7952987A/settings.ini   # the tuned picture settings
│   ├── tools/                    # the diagnostics (python / ps1 / js)
│   ├── docs/, config/
│   └── GTA6.ico
├── LICENSE                       # GPL-3.0-or-later (upstream's)
└── NOTICE                        # what this fork changed
```

### Absolute paths in the tooling

The scripts here are written for the machine they were made on, so a few of them
carry absolute paths. They are all overridable:

| Variable | Meaning | Default |
|---|---|---|
| `GTA6_ROOT` | where the game and the tooling live | `F:\GTA6` |
| `GTA6_LARP_DIR` | where the Larp runtime lives | `F:\GTA6\Larp\Larp` |
| `GTA6_PROBE_STATE` | the `probe_state.py` to use | next to `gta6-port/` |
| `GTA6_PLAY_LOG` | the runtime log to read | `…\Larp\Larp\logs\play.log` |

`gta6-port/runtime/game-dir.txt` holds the absolute path of the game folder. It
points at the user's own copy and is the one thing that must be right for the
runtime to find the title.

## Credits / Attribution

This fork is GPL-3.0-or-later, like everything it is built on.

- **[Larp](https://github.com/larpcity/larp)** (`GPL-3.0-or-later`) — the
  compatibility layer this port runs on. Its README is preserved verbatim in
  [`docs/README.larp.md`](docs/README.larp.md); its credits section names the
  foundations it stands on.
- **[VIctory](https://github.com/Marvisak/VIctory)** by Marvisak and
  contributors (`GPL-3.0-or-later`) — the original layer Larp derives from.
- **[Darner](https://github.com/tyr0nsur/Darner)** and contributors
  (`GPL-3.0-or-later`) — for DualSense HID, button prompts, `nv-profile`,
  HDR10, exposure, AMD `amdxc64` fixes, phone audio, direct mouse camera and
  the Z-ROX controller hold. The Darner launcher was used on this machine
  before the port moved to Larp; no Darner source is included here.
- **[XCL](https://github.com/ivall/xcl)** by ivall and contributors
  (`GPL-2.0-only`) — behavioural reference.
- The **gorilla tackle alien 6 port project** — the runtime patches listed
  above, the launcher, the tuning and the diagnostics under `gta6-port/`.

`NOTICE` records the modifications this fork makes.

## Legal note

Running a game you own, on hardware you own, with a compatibility layer, in a
jurisdiction where that is allowed, is between you and the game's publisher. This
repository ships none of the game's content and provides no way to obtain it.
