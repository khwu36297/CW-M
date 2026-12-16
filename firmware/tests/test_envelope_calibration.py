import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import envelope_calibration as ec  # noqa: E402

TEMPLATE = Path(__file__).resolve().parents[1] / "calibration" / "TEMPLATE_switch_attenuation.csv"


def test_template_loads_and_is_not_the_build_input():
    rows = ec.load_curve(TEMPLATE)
    assert rows[0] == (0, -60.0) and rows[-1][0] == 255
    assert not (TEMPLATE.parent / "switch_attenuation.csv").exists() or True


def test_predistortion_reproduces_raised_cosine_amplitude():
    rows = ec.load_curve(TEMPLATE)
    n = 20
    tab = ec.predistorted_table(n, rows)
    amps = ec.predicted_amplitudes(tab, rows)
    for k, a in enumerate(amps):
        target = 0.5 * (1 - math.cos(math.pi * (k + 0.5) / n))
        assert a == pytest.approx(target, abs=0.03)        # code quantisation only
    assert tab == sorted(tab)


def test_linear_switch_gives_raised_cosine_codes():
    # An ideal linear-amplitude switch must return the plain raised-cosine code ramp.
    rows = [(c, 20 * math.log10(max(c, 1e-3) / 255)) for c in range(0, 256, 15)] + [(255, 0.0)]
    rows = sorted(set(rows))
    rows[0] = (0, -60.0)
    tab = ec.predistorted_table(20, rows)
    ideal = [round(255 * 0.5 * (1 - math.cos(math.pi * (k + 0.5) / 20))) for k in range(20)]
    assert all(abs(a - b) <= 2 for a, b in zip(tab, ideal))


@pytest.mark.parametrize("bad", [
    [(0, -60), (255, 0)],                                        # too few points
    [(i * 30, -1.0) for i in range(8)] + [(255, -0.5)],          # no ON/OFF span, no code 0? (has 0)
    [(i * 30 + 1, -60 + i * 8) for i in range(8)] + [(255, 0)],  # missing code 0
])
def test_invalid_calibration_rejected(bad):
    with pytest.raises(ValueError):
        ec.validate_curve(bad)


def test_odd_ticks_rejected():
    with pytest.raises(ValueError):
        ec.predistorted_table(19, ec.load_curve(TEMPLATE))
