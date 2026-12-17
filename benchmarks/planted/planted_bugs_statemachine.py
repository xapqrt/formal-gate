# Statemachine-lane planted set: mutants of clatter/src/sequencer.js (537773e)
# transcribed to benchmarks/planted/sequencer_ref.py. Same table format as
# planted_bugs_v1.py: (id, class, description, [(clean_snippet, mutant_snippet)]).
# Snippets are matched/replaced on the sequencer_ref.py source.

MUTANTS = [
 ("S01-swing-parity-flipped", "value-semantics",
  "Swing parity flipped: odd steps get the delay and even steps get it early, inverting the groove.",
  [("base + amt if step % 2 == 0 else base - amt",
    "base - amt if step % 2 == 0 else base + amt")]),
 ("S02-step-wrap-dropped", "boundary",
  "Modulo-16 wrap dropped: current_step climbs past 15 and indexes pattern rows out of range / never loops.",
  [("self.current_step = (self.current_step + 1) % self.STEPS",
    "self.current_step = self.current_step + 1")]),
 ("S03-lookahead-window-shortened", "boundary",
  "Lookahead comparison flipped from < to >: the tick loop schedules nothing until the window has passed, audio falls behind.",
  [("while self.next_note_time < now + self.SCHEDULE_AHEAD:",
    "while self.next_note_time > now + self.SCHEDULE_AHEAD:")]),
 ("S04-bpm-clamp-open", "acceptance-lenience",
  "BPM clamps dropped: set_bpm(0) or set_bpm(9999) accepted, seconds_per_step divides by zero or schedules at absurd rates.",
  [("self.bpm = min(180, max(60, v))", "self.bpm = v")]),
 ("S05-swing-clamp-dropped", "acceptance-lenience",
  "Swing clamp dropped: set_swing(-40) accepted, odd-step duration exceeds the even one and the grid drifts backward.",
  [("self.swing = min(60, max(0, v))", "self.swing = v")]),
 ("S06-play-restarts-while-playing", "state-machine",
  "Play guard dropped: calling play while playing resets current_step and next_note_time and bumps run_id, killing scheduled audio mid-bar.",
  [("if self.playing:\n            return False",
    "if False:\n            return False")]),
 ("S07-stop-keeps-position", "state-machine",
  "Stop no longer resets the step counter: the next play resumes mid-bar instead of from step 0.",
  [("self.playing = False\n        self.current_step = 0",
    "self.playing = False")]),
 ("S08-stop-does-not-bump-run-id", "state-machine",
  "Stop forgets run_id += 1: stale scheduled onStep callbacks from the stopped run still fire and drive the UI.",
  [("def stop(self):\n        self.run_id += 1",
    "def stop(self):\n        pass")]),
 ("S09-first-step-offset-lost", "boundary",
  "Play start offset dropped: next_note_time = now instead of now + 0.06, the first hit fires before the context settles.",
  [("self.next_note_time = now + 0.06", "self.next_note_time = now")]),
 ("S10-swing-half-off", "value-semantics",
  "Swing amount halved: amt uses swing/200, so the groove is 50 percent shallower than the dial says.",
  [("amt = (self.swing / 100) * base", "amt = (self.swing / 200) * base")]),
]

VALID_CASES = "see sequencer parity smoke in sequencer_ref.py history; runner validates clean ref first"
