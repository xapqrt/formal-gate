# Python transcription of clatter/src/sequencer.js (537773e) core state machine,
# for the formal-gate statemachine-lane planted set. Faithful to the JS:
# same constants, clamps, wrap, swing parity, runId invalidation.
class Sequencer:
    LOOKAHEAD_MS = 25
    SCHEDULE_AHEAD = 0.1
    STEPS = 16

    def __init__(self):
        self.playing = False
        self.current_step = 0
        self.next_note_time = 0.0
        self.bpm = 120
        self.swing = 0  # percent applied to odd 16ths
        self.pattern = None
        self.rec = False
        self.selected_track = 0
        self.run_id = 0

    def seconds_per_step(self):
        return 60 / self.bpm / 4

    # Duration to wait AFTER scheduling  before the next step.
    # Swing delays odd 16ths: even->odd base+swing, odd->even base-swing.
    def step_duration(self, step):
        base = self.seconds_per_step()
        if not self.swing:
            return base
        amt = (self.swing / 100) * base
        return base + amt if step % 2 == 0 else base - amt

    def tick(self, now, scheduled):
        # Returns (steps_scheduled, new_next, new_step). JS: while nextNoteTime < now + AHEAD.
        n = 0
        while self.next_note_time < now + self.SCHEDULE_AHEAD:
            self.next_note_time += self.step_duration(self.current_step)
            self.current_step = (self.current_step + 1) % self.STEPS
            n += 1
        return n

    def play(self, now):
        if self.playing:
            return False
        self.run_id += 1
        self.playing = True
        self.current_step = 0
        self.next_note_time = now + 0.06
        return True

    def stop(self):
        self.run_id += 1
        self.playing = False
        self.current_step = 0
        return True

    def set_bpm(self, v):
        self.bpm = min(180, max(60, v))

    def set_swing(self, v):
        self.swing = min(60, max(0, v))

    def set_pattern(self, p):
        self.pattern = p
