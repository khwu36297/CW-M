"""Host model of the firmware Morse scheduler (line-by-line port of firmware/cw_tx/cw_scheduler.cpp).

No host C/C++ compiler is installed (checked 2026-12-15: g++, gcc, clang, cl not found), so the
C++ core cannot be executed on the PC. This port, driven by the tables PARSED FROM THE FIRMWARE
HEADERS, is used by firmware/tests to compare the tick-level output with the golden reference.
Keep it in lock-step with cw_scheduler.cpp (any change there must be mirrored here).

Run:  py firmware/tools/scheduler_model.py   -> firmware/validation/scheduler_model_timing.json
Status of results: CALCULATED (host model of firmware logic) - NOT a hardware measurement.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKETCH = ROOT / "firmware" / "cw_tx"


# ----------------------------------------------------------------------------- header parsing
def _strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def parse_defines(path: Path) -> dict[str, str]:
    out = {}
    for m in re.finditer(r"^\s*#define\s+(\w+)\s+(.+?)\s*$", _strip_comments(path.read_text(encoding="utf-8")), re.M):
        out[m.group(1)] = m.group(2)
    return out


def c_int(tok: str) -> int:
    tok = tok.strip().strip("()")
    return int(re.sub(r"[uUlL]+$", "", tok), 0)


def parse_array(path: Path, name: str) -> list[str]:
    text = _strip_comments(path.read_text(encoding="utf-8"))
    m = re.search(rf"\b{name}\s*\[[^\]]*\]\s*(?:PROGMEM\s*)?=\s*\{{(.*?)\}};", text, re.S)
    if not m:
        raise ValueError(f"array {name} not found in {path}")
    return [t.strip() for t in m.group(1).split(",") if t.strip()]


def load_morse(path: Path = SKETCH / "morse_table.h") -> dict:
    d = parse_defines(path)
    raw = [c_int(t) for t in parse_array(path, "MORSE_SEQ")]
    sb = c_int(d["MORSE_STATE_BIT"])
    seq = [(1 if b & sb else 0, b & 0x7F) for b in raw]
    return {"seq": seq, "raw": raw, "message": d["MORSE_MESSAGE"].strip('"'),
            "sha": d["MORSE_SEQUENCE_SHA256"].strip('"'), "count": c_int(d["MORSE_ELEMENT_COUNT"]),
            "total_units": c_int(d["MORSE_TOTAL_UNITS"]), "key_down_units": c_int(d["MORSE_KEY_DOWN_UNITS"]),
            "wpm_default": c_int(d["MORSE_WPM_DEFAULT"]), "wpm_max": c_int(d["MORSE_WPM_MAX"])}


def load_envelope(path: Path = SKETCH / "envelope_table.h") -> dict:
    d = parse_defines(path)
    return {"ramp": [c_int(t) for t in parse_array(path, "ENV_RAMP_UP")],
            "tick_hz": c_int(d["ENV_TABLE_TICK_HZ"]), "ramp_ticks": c_int(d["ENV_RAMP_TICKS"]),
            "full": c_int(d["ENV_FULL_SCALE"])}


def load_adf(path: Path = SKETCH / "adf4351_regs.h") -> dict:
    d = parse_defines(path)
    regs = {k[len("ADF4351_"):]: c_int(v) for k, v in d.items()
            if re.fullmatch(r"ADF4351_R\d(_RF_(ON|OFF))?", k)}
    seq_names = [t.replace("ADF4351_", "") for t in parse_array(path, "ADF4351_INIT_SEQ")]
    return {"regs": regs, "init_seq_names": seq_names, "init_seq": [regs[n] for n in seq_names]}


def select_flag(text: str, name: str, value: int) -> str:
    """Keep only the source a build with macro `name` = value compiles, for `#if NAME` / `#if !NAME` blocks
    (with optional #else). Other #if/#ifdef blocks are kept whole (both branches), which is conservative for
    the absence checks in firmware/tests."""
    out, stack = [], []          # stack entries: (is_flag_block, keep_current_branch)
    for line in text.splitlines(keepends=True):
        s = line.strip()
        m = re.fullmatch(r"#if\s+(!?)\s*(\w+)", s)
        if s.startswith("#if"):
            if m and m.group(2) == name:
                keep = bool(value) != bool(m.group(1))
                stack.append([True, keep])
                continue
            stack.append([False, True])
        elif s.startswith("#else") and stack and stack[-1][0]:
            stack[-1][1] = not stack[-1][1]
            continue
        elif s.startswith("#endif") and stack:
            flag = stack.pop()[0]
            if flag:
                continue
        if all(k for _, k in stack):
            out.append(line)
    return "".join(out)


def sequence_sha256(seq) -> str:
    return hashlib.sha256(json.dumps([list(e) for e in seq], separators=(",", ":")).encode()).hexdigest()


# ----------------------------------------------------------------------------- scheduler port
class Scheduler:
    """Port of cw_scheduler.cpp. Element index 0 = gap, 1..N = seq[idx-1]."""

    def __init__(self, seq, ramp, full, wpm, tick_hz=4000):
        self.seq, self.ramp, self.full, self.wpm = seq, ramp, full, wpm
        self.K = 1200 * tick_hz // 1000
        self.half = len(ramp) // 2
        if len(ramp) % 2 or self.K // wpm < len(ramp) + 1:
            raise ValueError("ramp/WPM combination refused (static_assert in firmware)")
        self.running = False
        self.cycles = 0
        self.carrier = 0          # CW_TEST_CARRIER build only (ECR-017): key-down ticks of the single element
        self.env_steps = None     # CW_TEST_ENV_STEPS build only (ECR-021): (codes, ticks per step)
        cfg = parse_defines(SKETCH / "config.h")
        self.mute_delay = c_int(cfg["CW_MUTE_DELAY_TICKS"])       # ECR-022
        self.unmute_lead = c_int(cfg["CW_UNMUTE_LEAD_TICKS"])
        self.rf = 0

    def ticks_of_units(self, u: int) -> int:
        return (u * self.K + self.wpm // 2) // self.wpm

    def _enter(self, idx, prev_state):
        self.idx, self.n, self.prev = idx, 0, prev_state
        if idx == 0:
            self.state = 0
            self.len = self.ticks_of_units(self.gap_units)
            self.next = 0 if self.finishing else 1
        elif self.carrier:
            self.state, self.len, self.next = 1, self.carrier, 0
        else:
            s, u = self.seq[idx - 1]
            self.state = s
            self.len = self.ticks_of_units(self.cum + u) - self.ticks_of_units(self.cum)
            self.next = 0 if idx == len(self.seq) else int(not s)

    def start(self, gap_units: int, repeat: bool):
        self.gap_units, self.repeat, self.finishing = gap_units, repeat, False
        self.cum, self.cycles = 0, 0
        self.carrier = 0
        self._enter(0, 0)
        self.running = True

    def start_carrier(self, gap_units: int, hold_ticks: int):
        """Port of cw_sched_start_carrier (CW_TEST_CARRIER=1 builds only)."""
        self.gap_units, self.repeat, self.finishing = gap_units, False, False
        self.cum, self.cycles = 0, 0
        self.carrier = hold_ticks if hold_ticks > len(self.ramp) else len(self.ramp) + 1
        self.step_n, self.step_i = 0, 0
        self._enter(0, 0)
        self.running = True

    def step(self):
        """Returns (key_ref, gate, env) for this tick, or None when finished."""
        if not self.running:
            return None
        ramp = False
        R, H, N = self.ramp, self.half, len(self.ramp)
        if self.next != self.state and self.n + H >= self.len:
            k = self.n + H - self.len
            level = R[k if self.next else N - 1 - k]
            ramp = True
        elif self.prev != self.state and self.n < H:
            k = self.n + H
            level = R[k if self.state else N - 1 - k]
            ramp = True
        else:
            level = self.full if self.state else 0
            if self.env_steps and self.carrier and self.state:     # ECR-021 calibration staircase
                codes, per = self.env_steps
                level = codes[self.step_i]
                self.step_n += 1
                if self.step_n >= per:
                    self.step_n = 0
                    self.step_i = (self.step_i + 1) % len(codes)
        # ECR-022 mute request (CwOut.rf): 0 only in the steady key-off window of a space/gap
        self.rf = 1 if (self.state or ramp or self.n < H + self.mute_delay or
                        (self.next and self.n + H + self.unmute_lead >= self.len)) else 0
        out = (self.state, 1 if (self.state or ramp) else 0, level)
        self.n += 1
        if self.n >= self.len:
            st = self.state
            if self.idx == 0:
                if self.finishing:
                    self.running = False
                else:
                    self.cum = 0
                    self._enter(1, st)
            elif self.carrier:
                self.cycles += 1
                self.finishing = True
                self._enter(0, st)
            elif self.idx < len(self.seq):
                self.cum += self.seq[self.idx - 1][1]
                self._enter(self.idx + 1, st)
            else:
                self.cycles += 1
                self.finishing = not self.repeat
                self._enter(0, st)
        return out


def simulate(wpm: int, gap_units: int = 7, repeat_cycles: int = 1, morse=None, env=None):
    """Run the scheduler. repeat_cycles = 1 -> CW_REPEAT=0 behaviour (send once, tail gap).
    For repeat_cycles > 1 the repeat mode is used and stopped after that many messages + gap."""
    morse = morse or load_morse()
    env = env or load_envelope()
    s = Scheduler(morse["seq"], env["ramp"], env["full"], wpm, env["tick_hz"])
    s.start(gap_units, repeat=repeat_cycles > 1)
    trace = []
    while True:
        o = s.step()
        if o is None:
            break
        trace.append(o)
        if repeat_cycles > 1 and s.cycles >= repeat_cycles and s.idx == 0 and s.n == 0:
            s.repeat = False      # let the scheduler finish with a tail gap
            s.finishing = True
            s.next = 0
    return trace, s


def edges(trace, field: int = 0) -> list[tuple[int, int]]:
    """[(tick, new_value)] for changes of one output field, starting with the first change."""
    out, prev = [], 0
    for i, o in enumerate(trace):
        if o[field] != prev:
            out.append((i, o[field]))
            prev = o[field]
    if prev:
        out.append((len(trace), 0))
    return out


def main() -> int:
    morse, env = load_morse(), load_envelope()
    tick_ms = 1000.0 / env["tick_hz"]
    report = {"status": "CALCULATED - host Python port of firmware scheduler (not a hardware measurement)",
              "message": morse["message"], "sequence_sha256": morse["sha"],
              "tick_ms": tick_ms, "ramp_ticks": env["ramp_ticks"], "runs": {}}
    for wpm in (20, 60, 25, 13):
        trace, _ = simulate(wpm)
        ke = edges(trace, 0)
        t0 = ke[0][0]
        ge = edges(trace, 1)
        report["runs"][str(wpm)] = {
            "key_ref_edges_ms_rel_first_mark": [[round((t - t0) * tick_ms, 3), v] for t, v in ke],
            "first_mark_tick": t0,
            "gate_lead_ms": (t0 - ge[0][0]) * tick_ms,
            "total_message_ms": (ke[-1][0] - t0) * tick_ms,
            "total_trace_ms": len(trace) * tick_ms,
        }
    out = ROOT / "firmware" / "validation" / "scheduler_model_timing.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    for w, r in report["runs"].items():
        print(f"{w:>3} WPM: message {r['total_message_ms']:.2f} ms, {len(r['key_ref_edges_ms_rel_first_mark'])} edges")
    print(f"wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
