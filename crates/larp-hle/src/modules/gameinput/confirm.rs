//! The title's own "press any button" prompts, answered by the runtime
//! itself (`LARP_AUTO_CONFIRM`).
//!
//! The title waits for a button at several points before the player has the
//! game: the splash's "PRESS SPACE", the intro's own prompt, and the
//! cinematic camera's prompt. The answer has to be a real button on a real
//! pad, read by the title through the game's own input path — the runtime's
//! input does not reach the title.
//!
//! The scripted input ([`script`](super::script)) can answer them, but it
//! needs a file on disk, and one bad line refuses the whole script. This is
//! the runtime's own answer: no file, no timing, no clock. A button is
//! pressed on the pad the script would have used, again and again, until
//! the title is in play and the player has the game.
//!
//! It is on unless it is turned off (`LARP_AUTO_CONFIRM=0`), and it stops
//! as soon as the title is playable, so it never fights the player.

use std::time::{Duration, Instant};

use super::{A, PadState, Source, X, Y};

/// How long a press is held.
const HELD: Duration = Duration::from_millis(120);
/// The gap between two presses.
const GAP: Duration = Duration::from_millis(1500);

/// The host's pad with the runtime's own confirm presses on it.
pub(super) struct Confirm {
    host: Box<dyn Source>,
    /// The pad the presses are played on (the one the script uses).
    slot: usize,
    /// When the next press is due.
    next: Instant,
    /// Whether the press is down now.
    down: bool,
    /// When the press ends.
    up: Option<Instant>,
    /// Which button in the turn it is.
    turn: usize,
    /// Whether the runtime has answered the title's prompts.
    enabled: bool,
    /// Whether the runtime has stopped answering them.
    stopped: bool,
}

impl Confirm {
    /// The confirm presses, on the pad slot `slot`.
    fn new(host: Box<dyn Source>) -> Self {
        let enabled = !std::env::var("LARP_AUTO_CONFIRM").is_ok_and(|v| v.trim() == "0");
        if enabled {
            tracing::info!(
                "gameinput: the runtime answers the title's own prompts (LARP_AUTO_CONFIRM)"
            );
        }
        Self {
            host,
            slot: 0,
            next: Instant::now(),
            down: false,
            up: None,
            turn: 0,
            enabled,
            stopped: false,
        }
    }

    /// The buttons pressed, in turn: the confirm button first, then the
    /// others, so a prompt that wants something else is answered too.
    ///
    /// The CANCEL button is NOT among them. It is the one that undoes a
    /// menu: pressing it while the front end is up would walk the player
    /// back out of the very screen the runtime is trying to advance. The
    /// input script (`input.txt`) presses the cancel button itself, on
    /// purpose and rarely; the runtime's own safety net does not.
    fn buttons() -> [u32; 3] {
        [A, X, Y]
    }

    /// The buttons down now.
    fn advance(&mut self) -> u32 {
        if !self.enabled || self.stopped {
            return 0;
        }
        // The player has the game: stop. These presses are the runtime's,
        // and they must not fight the person playing.
        //
        // The test is `in_real_gameplay`, not `playable`: during the opening
        // cinematic every flag says "in play" (the front end is not up, a
        // local player exists, the gameplay camera director is the dominant
        // one), so stopping there left the title on its cinematic frame
        // with no button press ever reaching it. The game could not be
        // started at all. The world being drawn is the ground truth.
        if crate::vehicle::in_real_gameplay() {
            self.stopped = true;
            self.down = false;
            self.up = None;
            tracing::info!(
                "gameinput: the title is in play; the runtime stops answering its prompts"
            );
            return 0;
        }
        let now = Instant::now();
        if let Some(at) = self.up {
            if at <= now {
                self.down = false;
                self.up = None;
            }
        }
        if !self.down && self.next <= now {
            self.down = true;
            self.up = Some(now + HELD);
            self.next = now + GAP;
            self.turn = self.turn.wrapping_add(1);
        }
        if !self.down {
            return 0;
        }
        Self::buttons()[(self.turn - 1) % Self::buttons().len()]
    }
}

impl Source for Confirm {
    fn pad(&mut self, slot: usize) -> Option<PadState> {
        let host = self.host.pad(slot);
        if slot != self.slot {
            return host;
        }
        let buttons = self.advance();
        let mut pad = host.unwrap_or_default();
        pad.buttons |= buttons;
        Some(pad)
    }
    fn keys(&mut self) -> Vec<super::KeyState> {
        self.host.keys()
    }
    fn rumbler(&self) -> super::Rumbler {
        self.host.rumbler()
    }
}

/// The host's input with the runtime's own confirm presses on pad slot 0.
pub(super) fn wrap(host: Box<dyn Source>) -> Box<dyn Source> {
    Box::new(Confirm::new(host))
}
