from __future__ import annotations

from power_alerter.gpio_reader import Debouncer


def test_debouncer_emits_after_stable_window() -> None:
    d = Debouncer(debounce_s=0.05)
    assert d.push((1, 1), 0.0) is None
    assert d.push((1, 1), 0.02) is None
    assert d.push((1, 1), 0.06) == (1, 1)


def test_debouncer_resets_on_change() -> None:
    d = Debouncer(debounce_s=0.05)
    assert d.push((1, 1), 0.0) is None
    assert d.push((1, 1), 0.06) == (1, 1)
    assert d.push((0, 1), 0.10) is None
    assert d.push((0, 1), 0.11) is None
    assert d.push((0, 1), 0.20) == (0, 1)
