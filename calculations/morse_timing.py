"""Firmware-independent Morse timing generator (golden reference).

Course rule (Design Instruction s3.4, p3): dot = 1200/wpm ms, dash = 3 dots,
gap inside a character = 1 dot, gap between characters = 3 dots,
gap between words = 7 dots.

Gap ownership (to avoid double counting, Master Brief s3.2):
  * encode_char() emits ONLY marks and the 1-unit intra-character gaps BETWEEN them
    (no trailing gap after the last mark);
  * schedule() inserts exactly one gap between consecutive characters: 3 units, or
    7 units when the characters are separated by one or more spaces.
  * The sequence starts with the first mark and ends with the last mark (no leading
    or trailing silence); repeat spacing is a separate firmware parameter.

RF envelope (~5 ms rise/fall) is NOT added to element durations here: keying edges
are defined as the 50 % envelope points of the nominal element boundaries
(see reports/keying_trade_study.md). This module therefore describes the keying
command timing that the Arduino firmware must reproduce exactly.

Run:  py calculations/morse_timing.py   -> writes calculations/output/morse_golden_20wpm.json
"""
from __future__ import annotations

import hashlib
import json

from params import P, ensure_output_dir, revision

# International Morse code (ITU-R M.1677-1) - letters, digits and common punctuation.
MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.",
    "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..", "M": "--", "N": "-.",
    "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.", "S": "...", "T": "-", "U": "..-",
    "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--", "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    "/": "-..-.", "?": "..--..", ".": ".-.-.-", ",": "--..--", "=": "-...-",
}

DOT, DASH, INTRA, INTER_CHAR, INTER_WORD = 1, 3, 1, 3, 7


def dot_ms(wpm: float) -> float:
    if not (0 < wpm <= P("cw", "wpm_max")):
        raise ValueError(f"wpm must be in (0, {P('cw', 'wpm_max')}] (R-03)")
    return 1200.0 / wpm


def encode_char(ch: str) -> list[tuple[int, int]]:
    """Return [(key_state, units), ...] for one character, no trailing gap."""
    code = MORSE.get(ch.upper())
    if code is None:
        raise ValueError(f"character {ch!r} has no Morse code in table")
    out: list[tuple[int, int]] = []
    for i, sym in enumerate(code):
        if i:
            out.append((0, INTRA))
        out.append((1, DOT if sym == "." else DASH))
    return out


def tokenize(message: str) -> list[list[str]]:
    """Split into words; consecutive/leading/trailing spaces collapse (one word gap)."""
    if not message.strip():
        raise ValueError("message is empty")
    return [list(w) for w in message.upper().split()]


def schedule(message: str) -> list[tuple[int, int]]:
    """Unit-based key sequence for the whole message."""
    seq: list[tuple[int, int]] = []
    for wi, word in enumerate(tokenize(message)):
        if wi:
            seq.append((0, INTER_WORD))
        for ci, ch in enumerate(word):
            if ci:
                seq.append((0, INTER_CHAR))
            seq.extend(encode_char(ch))
    return seq


def to_ms(seq: list[tuple[int, int]], wpm: float) -> list[tuple[int, float]]:
    d = dot_ms(wpm)
    return [(s, u * d) for s, u in seq]


def edges_ms(seq: list[tuple[int, int]], wpm: float) -> list[tuple[float, int]]:
    """Absolute key-change instants: [(t_ms, new_state)], starting at t=0 key-down."""
    t, out, d = 0.0, [], dot_ms(wpm)
    for s, u in seq:
        out.append((round(t, 6), s))
        t += u * d
    out.append((round(t, 6), 0))
    return out


def total_units(seq) -> int:
    return sum(u for _, u in seq)


def golden(message: str | None = None, wpm: float | None = None) -> dict:
    message = message or P("cw", "message")
    wpm = wpm or P("cw", "wpm_default")
    seq = schedule(message)
    units = total_units(seq)
    d = dot_ms(wpm)
    canonical = json.dumps(seq, separators=(",", ":"))
    return {
        "status": "CALCULATED golden reference (keying command timing, envelope 50 % points)",
        "parameter_revision": revision(),
        "message": message,
        "wpm": wpm,
        "dot_ms": d, "dash_ms": 3 * d, "intra_gap_ms": d, "inter_char_gap_ms": 3 * d,
        "inter_word_gap_ms": 7 * d,
        "total_units": units,
        "total_duration_ms": units * d,
        "key_down_units": sum(u for s, u in seq if s),
        "duty_cycle": sum(u for s, u in seq if s) / units,
        "sequence_units": seq,
        "sequence_sha256": hashlib.sha256(canonical.encode()).hexdigest(),
        "edges_ms": edges_ms(seq, wpm),
        "per_char_codes": {ch: MORSE[ch] for ch in sorted(set(message.replace(" ", "")))},
    }


def ascii_trace(seq, width_per_unit: int = 1) -> str:
    return "".join(("=" if s else "_") * u * width_per_unit for s, u in seq)


def main() -> dict:
    g = golden()
    out = ensure_output_dir() / f"morse_golden_{int(g['wpm'])}wpm.json"
    out.write_text(json.dumps(g, indent=1), encoding="utf-8")
    print(f"'{g['message']}' @ {g['wpm']} WPM: dot {g['dot_ms']} ms, {g['total_units']} units, "
          f"{g['total_duration_ms']:.0f} ms, key-down duty {g['duty_cycle']:.3f}")
    print(ascii_trace(schedule(g["message"])))
    print(f"sha256(sequence) = {g['sequence_sha256']}")
    print(f"Wrote {out}")
    return g


if __name__ == "__main__":
    main()
