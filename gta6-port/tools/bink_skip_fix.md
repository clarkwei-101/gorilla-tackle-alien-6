# Bink skip fix — GTA 6 intro freeze on `LARP_SKIP_INTRO=1`

**Status: prepared, NOT applied.** The patch is in `bink_skip_fix.patch` next to
this file. The Larp source under
`F:\GTA6\CACHE\_dl\larp-src\larp-main` has **not** been modified.

---

## 1. The bug

`crates/larp-hle/src/modules/bink.rs` wraps the title's Bink2 exports. When a
movie is skipped, the wrappers answered with the wrong values, so the title
waited for a frame that never came.

The wrappers, before the fix (lines 242–252 of the original file):

```rust
// No waiting for the frame's time; nothing to skip; decoding done at once
// (a started asynchronous decode is reported started and finished); no
// advancing or seeking off the last frame.
wrapper!(wait, 1, 0);
wrapper!(should_skip, 2, 0);
wrapper!(do_frame, 3, 0);
wrapper!(do_frame_async, 4, 1);
wrapper!(do_frame_async_multi, 5, 1);
wrapper!(do_frame_async_wait, 6, 1);
wrapper!(next_frame, 7, 0);
wrapper!(goto, 8, 0);
```

The real Bink2 SDK says:

| Export | Returns TRUE (non-zero) when | Returns FALSE (0) when |
|---|---|---|
| `BinkWait(h, usUntilFrameDone)` | the frame is **ready** | the frame's time has **not** arrived yet |
| `BinkShouldSkip(h)` | the **user asked to skip** the movie | the user did not |
| `BinkNextFrame(h)` | it **advanced** to the next frame | it did not |
| `BinkGoto(h, frame)` | it **seeked** | it did not |

So for a skipped movie the module was answering:

* `BinkWait` → `0` = "the frame is **not** ready"
* `BinkShouldSkip` → `0` = "the user did **not** ask to skip"

The title's player loop is effectively:

```c
while (!BinkShouldSkip(hBink) && !BinkWait(hBink, 0)) {
    /* the frame is not ready yet: keep waiting */
}
```

With **both** answers `0`, neither arm of the loop is ever satisfied: the title
never learns the movie is over and never learns it should move on. It spins
forever on the last frame.

The module's own doc comment claimed the opposite:

```rust
//! frame of it is decoded, so the title's own end-of-movie check ends it at
//! once.
```

That claim is false: parking `frame_num = frames` only helps a title that
checks the frame number itself. This title asks the DLL, and the DLL is being
answered `0`.

### Evidence from this machine

`F:\GTA6\Larp\Larp\logs\play.log` (2026-12-07) shows exactly this:

```
2026-12-07T10:23:05.879058Z  INFO larp_hle::modules::bink: Bink movies are skipped mode=Intro
2026-12-07T10:30:16.968274Z  INFO larp_hle::modules::bink: Bink movie width=3840 height=2160 frames=450 looping=false skip=true
```

The intro (3840x2160, 450 frames) is correctly detected and `skip=true`. After
that the log continues to the end of the file with nothing but
`larp_gpu::host` frame timing lines at a steady 60 fps — the title is alive,
presenting the **last frame of the intro** over and over, never leaving it.

---

## 2. The fix

Two values change, in one place:

```rust
wrapper!(wait, 1, 1);         // was 0: the frame of a skipped movie IS ready
wrapper!(should_skip, 2, 1);  // was 0: a skipped movie IS one to skip
```

`BinkNextFrame` and `BinkGoto` stay at `0`: a skipped movie is parked on its
last frame and must not advance off it.

### Why this option (and not the others)

The four options were evaluated:

* **(a) `BinkWait` → non-zero only.** *Insufficient on its own.* It makes the
  title's `!BinkWait(...)` arm of the loop false, so the loop exits — but only
  if the title exits the loop *on the wait*. A title that treats
  `BinkShouldSkip` as the authoritative "the user wants out" signal and uses
  `BinkWait` merely as a frame timer still needs the skip flag to stop.
* **(b) `BinkShouldSkip` → 1 only.** *Insufficient on its own.* `BinkShouldSkip`
  is a *poll* of the user's input, not a "the movie is over" signal. A title
  that waits on `BinkWait` for the current frame before it looks at the skip
  flag would still block on a frame that never becomes ready.
* **(c) Both (a) and (b).* ← **chosen.**** This is the only option where the
  title cannot block: whichever way the title is written — check the skip flag
  first, or check the wait first — it learns that the movie is over and that it
  should move on. It also matches the SDK's semantics exactly: a skipped movie's
  frame *is* ready (it is already on the last frame, decoded or not), and it
  *is* a movie the user asked to skip.
* **(d) Park on `frames - 1`.** *Rejected.* It does not address the real
  problem. The title does not read `frame_num` to decide the movie is over; it
  asks the DLL. Parking one frame earlier would make the title show a real
  frame of the intro — the very thing the skip is meant to avoid — and it would
  still have to be told the movie is over.

Two answers are needed because the title's loop has two exits, and the patch
closes both.

### No new state was needed

The question "does the wrapper know whether *this* movie was skipped?" is
answered by the code that was already there.

`skipped()` already keeps a per-movie flag. The state lives in:

```rust
/// Open movies seen so far, and whether each is skipped.
static MOVIES: Mutex<Option<HashMap<usize, bool>>> = Mutex::new(None);
```

keyed by the movie handle (`movie as usize`), and `skipped()` decides once per
movie and caches it:

```rust
fn skipped(movie: *mut Movie) -> bool {
    if movie.is_null() {
        return false;
    }
    let mut movies = movies();
    let movies = movies.get_or_insert_with(HashMap::new);
    let skip = *movies.entry(movie as usize).or_insert_with(|| { /* decide once */ });
    // ...
    skip
}
```

And the `wrapper!` macro gives the wrapper the handle as its very first
argument, so the wrapper already has everything it needs:

```rust
macro_rules! wrapper {
    ($name:ident, $i:literal, $skipped:expr) => {
        extern "system" fn $name(movie: *mut Movie, a: usize, b: usize, c: usize) -> usize {
            if skipped(movie) {
                return $skipped;
            }
            forward($i, movie, a, b, c)
        }
    };
}
```

So the third macro argument is simply **the value the wrapper returns when
the movie is skipped** — and the fix is entirely a change of that argument.
No new flag, no new map, no new plumbing.

The `Mode` enum and the skip decision are untouched:

```rust
enum Mode { Off, NotLooping, All, Intro }
```

with `wanted` computed in `skipped()`:

```rust
let wanted = if mode == Mode::Intro as u8 {
    let first = !FIRST_SEEN.swap(true, Ordering::Relaxed);
    first && (m.width, m.height, m.frames) == INTRO
} else {
    !looping || mode == Mode::All as u8
};
let skip = m.frames > 0 && wanted;
```

---

## 3. What the patch changes

`crates/larp-hle/src/modules/bink.rs`, five hunks:

1. **Module doc (lines 1–9).** The claim that "the title's own end-of-movie
   check ends it at once" is corrected: a skipped movie is reported as one the
   user asked to skip and whose frame is ready.
2. **`wrapper!(wait, 1, 1)` and `wrapper!(should_skip, 2, 1)`** — the fix.
3. **The comment above the wrappers** rewritten to say what the two answers
   mean and why both are needed.
4. **The test** binds `BinkShouldSkip` and asserts the new behaviour, and the
   three `wait(...) == 0` assertions become `wait(...) == 1`.
5. **The `CALLS` counter** in the test goes from `2` to `3`, because the
   non-skipped (looping) movie now also reaches the DLL through the
   `BinkShouldSkip` wrapper.

Nothing outside the module changes. No new dependency, no new symbol, no
change to the `Movie` layout or its offsets, no change to `Mode`, no change
to the loader wiring.

### The `Movie` layout is unchanged

```rust
#[repr(C)]
struct Movie {
    width: u32,        // 0x00
    height: u32,       // 0x04
    frames: u32,       // 0x08
    frame_num: u32,    // 0x0C
    last_frame_num: u32, // 0x10
    frame_rate: u32,   // 0x14
    frame_rate_div: u32, // 0x18
    read_error: u32,   // 0x1C
    open_flags: u32,   // 0x20
}
const _: () = assert!(std::mem::offset_of!(Movie, open_flags) == 0x20);
```

The handle (`HBINK`) is the pointer to the start of this structure; the module
never calls `BinkOpen`/`BinkOpenWithOptions` itself — the title opens the
movie and passes the handle to every wrapped export, and the module reads the
structure through that pointer.

---

## 4. How the patch was verified

The patched file was compiled and its unit tests were run in an isolated
harness (`F:\GTA6\GTA6-PC\tools\.patchwork\binkcheck`) that stubs only the two
items `bink.rs` imports from elsewhere (`larp_loader::{ImportResolver,
Provenance, Resolution}` and `larp_pe::ImportSymbol`). The module itself was
compiled **verbatim**.

* Patched file: **2 passed, 0 failed**.
* Reverting only the two wrapper values to `0` while keeping the new
  assertions: **FAILED** as it should —
  `assertion left == right failed, left: 0, right: 1` at
  `bink.rs:363`. So the new test really does catch the freeze bug.
* `cargo clippy --all-targets`: **clean**, no warnings.
* `git apply --check` against the untouched source: **exit 0** — it applies
  cleanly.
* Round trip: applying the patch to a copy of the original produced a file
  whose content is **byte-identical** to the tested file (only the line
  endings differ, see below).

The tests were not run against the real workspace, because that needs the
whole dependency tree to compile (see §6).

---

## 5. Applying the patch and rebuilding

### 5.1 Apply

```powershell
cd F:\GTA6\CACHE\_dl\larp-src\larp-main
git apply --verbose F:\GTA6\GTA6-PC\tools\bink_skip_fix.patch
```

Note: the source tree at `F:\GTA6\CACHE\_dl\larp-src\larp-main` is **not a git
repository** (there is no `.git` in it), but `git apply` works outside a
repository — it only needs the patch and the working tree. `git apply --check`
was verified to work there.

If `git apply` refuses because of line endings, apply it by hand or use:

```powershell
git apply --whitespace=nowarn F:\GTA6\GTA6-PC\tools\bink_skip_fix.patch
```

**Line endings.** The source file uses **LF**. `git apply` on this machine
writes **CRLF** (git's Windows default), which the compiler does not care
about but which shows up as a whole-file diff. To keep the file LF, either
run `git apply` and then convert the file back, or edit it in an editor that
preserves LF. The patch file itself is stored with **LF** endings, which is
what makes `git apply` find its context.

To undo: `git apply -R F:\GTA6\GTA6-PC\tools\bink_skip_fix.patch`.

### 5.2 Build

`cargo` is **installed but not on `PATH`**. It lives at
`C:\Users\Administrator\.cargo\bin`.

```powershell
$env:PATH = "C:\Users\Administrator\.cargo\bin;$env:PATH"
cd F:\GTA6\CACHE\_dl\larp-src\larp-main
cargo build --release -p larp
```

That produces:

```
F:\GTA6\CACHE\_dl\larp-src\larp-main\target\release\larp.exe
```

The crate is `larp` (`apps/larp/Cargo.toml`); the patched code is in the
`larp-hle` crate (`crates/larp-hle`), which `larp` depends on.

Requirements, all present on this machine:

| Need | Found |
|---|---|
| Rust toolchain | 1.98.1 (`rustc 1.98.1`), `x86_64-pc-windows-msvc`, per `rust-toolchain.toml` |
| MSVC linker | Visual Studio 2022 BuildTools, MSVC 14.44.35207 |
| Windows SDK | 10.0.26100.0 |
| `dxc.exe` (needed by `apps/larp/build.rs`) | `C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\dxc.exe` |

`apps/larp/build.rs` compiles the replacement shaders with `dxc` into
`target/shader-replace/`. It finds `dxc` in the Windows Kits automatically;
set `DXC` if it ever cannot.

**The build is cold.** There is no `target/` directory in
`F:\GTA6\CACHE\_dl\larp-src\larp-main` at all, so the first build compiles
every crate and every dependency from scratch. Expect it to take a while. The
optional profiles `diag` and `tracy` (both in the root `Cargo.toml`) use their
own output folders and are not needed here.

### 5.3 Install

`run-tuned.ps1` runs **this** file:

```powershell
$bin = 'F:\GTA6\Larp\Larp\bin'
...
$p = Start-Process -FilePath (Join-Path $bin 'larp.exe') ...
```

So the rebuilt binary has to be copied over it:

```powershell
Copy-Item F:\GTA6\CACHE\_dl\larp-src\larp-main\target\release\larp.exe `
          F:\GTA6\Larp\Larp\bin\larp.exe -Force
```

Back the old one up first if you want to fall back:

```powershell
Copy-Item F:\GTA6\Larp\Larp\bin\larp.exe F:\GTA6\Larp\Larp\bin\larp.exe.bak
```

Two things about the folder:

* `larp.exe` is **not** the only thing in `bin`. `bin\D3D12\`, `bin\dlss\`,
  `bin\fsr\` and `bin\shader-replace\` must stay where they are — the
  `shader-replace` folder is loaded from the working directory (see below).
* `run-tuned.ps1` does `Set-Location $bin` before starting the process, because
  `larp.exe` exports `D3D12SDKPath = ".\D3D12\"` and Windows resolves that
  against the **working directory**. Copying the binary into `bin` is enough;
  do not move it elsewhere.

After the copy, update `F:\GTA6\Larp\Larp\BUILD.txt` if it names the build (it
currently reads):

```
larp v1.1.6 [Windows NVIDIA / Stable] - main c048b3a - bin\larp.exe SHA-256 AC64BEA2F372CD341448E34CF246C9B3773B736FE71B84EDC25BDBB9A5673D12
```

The SHA-256 changes with the new binary:

```powershell
(Get-FileHash F:\GTA6\Larp\Larp\bin\larp.exe -Algorithm SHA256).Hash
```

Note that the `larp.exe` file itself carries **no version resource** (its
`FileVersion` is empty), so `BUILD.txt` is the only place the version is
recorded.

### 5.4 Test

`run-tuned.ps1` already sets `LARP_SKIP_INTRO = '1'`, so no change is needed
there — it is the setting that triggers the bug.

```powershell
cd F:\GTA6\Larp\Larp
.\run-tuned.ps1
```

The log that proves the fix:

```
F:\GTA6\Larp\Larp\logs\play.log
```

Before the fix the last Bink line is `Bink movie ... skip=true` and the file
then fills with `larp_gpu::host` frame timing lines forever. After the fix
the title should leave the intro and the run should carry on to the menu and
the game.

`run-tuned.ps1` also passes `-skipToIIS` to the title unless `-Intro` is
given. To watch the intro path specifically, run it with `-Intro`.

---

## 6. What could not be verified here

* The patch was **not** applied to
  `F:\GTA6\CACHE\_dl\larp-src\larp-main`, as instructed. The source tree is
  unmodified.
* The patched module was compiled and tested in the standalone harness, not as
  part of the workspace, because compiling the workspace needs the whole
  dependency tree (a cold build — there is no `target/` directory).
  The harness stubs only `ImportResolver`/`Provenance`/`Resolution` and
  `ImportSymbol`; the module's own code is verbatim.
* The patch does not change the build, so a workspace build failure, if there
  is one, would be unrelated to it.
