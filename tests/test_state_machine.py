from __future__ import annotations

import pytest

from power_alerter.state_machine import (
    AggregateState,
    StateRuntime,
    alert_for_transition,
    classify,
    process_stable_sample,
)


@pytest.mark.parametrize(
    "a,b,expected",
    [
        (True, True, AggregateState.nominal),
        (False, False, AggregateState.out),
        (True, False, AggregateState.degraded),
        (False, True, AggregateState.degraded),
    ],
)
def test_classify(a: bool, b: bool, expected: AggregateState) -> None:
    assert classify(a, b) == expected


@pytest.mark.parametrize(
    "prev,new,kind",
    [
        (AggregateState.nominal, AggregateState.degraded, "power_degraded"),
        (AggregateState.nominal, AggregateState.out, "power_out"),
        (AggregateState.degraded, AggregateState.out, "power_out"),
        (AggregateState.degraded, AggregateState.nominal, "power_restored"),
        (AggregateState.out, AggregateState.nominal, "power_restored"),
        (AggregateState.nominal, AggregateState.nominal, None),
        (AggregateState.out, AggregateState.degraded, None),
    ],
)
def test_alert_for_transition(
    prev: AggregateState, new: AggregateState, kind: str | None
) -> None:
    assert alert_for_transition(prev, new) == kind


def test_process_baseline_no_transition() -> None:
    rt = StateRuntime()
    r = process_stable_sample(rt, True, True)
    assert r.state == AggregateState.nominal
    assert r.transitioned is False
    assert r.alert_kind is None


def test_process_nominal_to_degraded() -> None:
    rt = StateRuntime()
    process_stable_sample(rt, True, True)
    r = process_stable_sample(rt, True, False)
    assert r.state == AggregateState.degraded
    assert r.transitioned is True
    assert r.alert_kind == "power_degraded"


def test_process_nominal_to_out() -> None:
    rt = StateRuntime()
    process_stable_sample(rt, True, True)
    r = process_stable_sample(rt, False, False)
    assert r.state == AggregateState.out
    assert r.transitioned is True
    assert r.alert_kind == "power_out"


def test_process_degraded_to_out() -> None:
    rt = StateRuntime()
    process_stable_sample(rt, True, True)
    process_stable_sample(rt, True, False)
    r = process_stable_sample(rt, False, False)
    assert r.state == AggregateState.out
    assert r.transitioned is True
    assert r.alert_kind == "power_out"


def test_process_out_to_nominal() -> None:
    rt = StateRuntime()
    process_stable_sample(rt, True, True)
    process_stable_sample(rt, False, False)
    r = process_stable_sample(rt, True, True)
    assert r.state == AggregateState.nominal
    assert r.transitioned is True
    assert r.alert_kind == "power_restored"
