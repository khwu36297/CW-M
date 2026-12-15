import pytest

import morse_timing as mt

MSG = "DE INSTED HELLO K"


def test_dot_lengths():
    assert mt.dot_ms(20) == 60.0
    assert mt.dot_ms(60) == 20.0
    assert mt.dot_ms(12) == 100.0
    for bad in (0, -5, 61):
        with pytest.raises(ValueError):
            mt.dot_ms(bad)


@pytest.mark.parametrize("ch,expected", [
    ("D", [(1, 3), (0, 1), (1, 1), (0, 1), (1, 1)]),
    ("E", [(1, 1)]),
    ("I", [(1, 1), (0, 1), (1, 1)]),
    ("N", [(1, 3), (0, 1), (1, 1)]),
    ("S", [(1, 1), (0, 1), (1, 1), (0, 1), (1, 1)]),
    ("T", [(1, 3)]),
    ("H", [(1, 1), (0, 1)] * 3 + [(1, 1)]),
    ("L", [(1, 1), (0, 1), (1, 3), (0, 1), (1, 1), (0, 1), (1, 1)]),
    ("O", [(1, 3), (0, 1), (1, 3), (0, 1), (1, 3)]),
    ("K", [(1, 3), (0, 1), (1, 1), (0, 1), (1, 3)]),
])
def test_each_message_character(ch, expected):
    assert mt.encode_char(ch) == expected
    assert mt.encode_char(ch.lower()) == expected


def test_no_trailing_gap_in_character():
    for ch in "DEINSTHLOK":
        seq = mt.encode_char(ch)
        assert seq[0][0] == 1 and seq[-1][0] == 1


def test_tokenization_collapses_spaces():
    assert mt.tokenize("  DE   INSTED ") == [list("DE"), list("INSTED")]
    with pytest.raises(ValueError):
        mt.tokenize("   ")
    with pytest.raises(ValueError):
        mt.schedule("DE #")


def _independent_units(message: str) -> int:
    # Independent count: marks + intra gaps per char, + 3 per char boundary, + 7 per word boundary.
    words = message.split()
    total = 0
    for w in words:
        for ch in w:
            code = mt.MORSE[ch]
            total += sum(1 if s == "." else 3 for s in code) + (len(code) - 1)
        total += 3 * (len(w) - 1)
    return total + 7 * (len(words) - 1)


def test_message_total_units():
    seq = mt.schedule(MSG)
    assert mt.total_units(seq) == 129 == _independent_units(MSG)


def test_gap_inventory():
    seq = mt.schedule(MSG)
    gaps = [u for s, u in seq if s == 0]
    assert gaps.count(7) == 3                         # 3 word boundaries
    assert gaps.count(3) == (2 - 1) + (6 - 1) + (5 - 1) + 0  # 10 char boundaries
    assert set(gaps) <= {1, 3, 7}
    # strict alternation, no two consecutive gaps or marks
    for (a, _), (b, _) in zip(seq, seq[1:]):
        assert a != b


def test_golden_20wpm():
    g = mt.golden(MSG, 20)
    assert g["dot_ms"] == 60 and g["dash_ms"] == 180 and g["intra_gap_ms"] == 60
    assert g["inter_char_gap_ms"] == 180 and g["inter_word_gap_ms"] == 420
    assert g["total_duration_ms"] == 129 * 60
    assert g["edges_ms"][0] == (0.0, 1)
    assert g["edges_ms"][-1] == (7740.0, 0)


def test_golden_hash_regression():
    # Locks the exact sequence; any encoder change must be deliberate (update + change log).
    assert mt.golden(MSG, 20)["sequence_sha256"] == \
        "f692c66ba01f182499a03e6b6606ca7483984d0379c2a02f02a54f1b838b9668"


@pytest.mark.parametrize("wpm", [5, 12, 20, 25, 30, 40, 60])
def test_speed_scaling(wpm):
    g = mt.golden(MSG, wpm)
    assert g["total_duration_ms"] == pytest.approx(129 * 1200 / wpm)
    assert g["total_units"] == 129


def test_paris_standard_word_is_50_units():
    # PARIS + one word gap = 50 units (definition of WPM).
    assert mt.total_units(mt.schedule("PARIS")) + 7 == 50
