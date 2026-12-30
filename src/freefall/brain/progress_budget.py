"""Bounded extra time/turns earned by newly delivered answer evidence.

This is a scheduling policy, not a fact checker or safety decision. It never
retries a command, ignores a refusal, grants permission, or extends a custom cap.
"""
from dataclasses import dataclass, field
import hashlib
from ..redact import redact
from ..typed_text import scrub as scrub_typed


@dataclass
class ProgressBudget:
    seconds: float
    turns: int
    hard_seconds: float = 300.0
    hard_turns: int = 20
    step_seconds: float = 60.0
    step_turns: int = 3
    seen: set[str] = field(default_factory=set)
    pending: bool = False

    def observe(self, timings, elapsed, turn, stopped=False):
        if stopped:
            return False
        # A delivered written answer is observable progress in output, not an
        # independently proven fact. Clicks/turns, status chatter and duplicate
        # answers do not count. Reserve only one extension per new output.
        for t in timings:
            if (t.dispatched_t is None or t.extra.get("answer_ack") is not True
                    or t.extra.get("error") or t.extra.get("verdict") == "deny" or t.extra.get("skipped")):
                continue
            verb, _, text = t.command.partition(" ")
            if verb not in ("answer", "el_answer") or len(text.strip()) < 30:
                continue
            digest = hashlib.sha256(" ".join(scrub_typed(redact(text)).split()).encode()).hexdigest()
            if digest not in self.seen:
                self.seen.add(digest)
                self.pending = True
        if not self.pending or (self.seconds - elapsed > 45 and self.turns - turn > 2):
            return False
        self.pending = False
        seconds, turns = min(self.hard_seconds, self.seconds + self.step_seconds), min(self.hard_turns, self.turns + self.step_turns)
        if (seconds, turns) == (self.seconds, self.turns):
            return False
        self.seconds, self.turns = seconds, turns
        return True
