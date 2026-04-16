from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class AggregateState(str, Enum):
    nominal = "nominal"
    degraded = "degraded"
    out = "out"


def classify(a_ok: bool, b_ok: bool) -> AggregateState:
    if a_ok and b_ok:
        return AggregateState.nominal
    if not a_ok and not b_ok:
        return AggregateState.out
    return AggregateState.degraded


AlertKind = str


def alert_for_transition(
    previous: AggregateState, new: AggregateState
) -> AlertKind | None:
    if previous == new:
        return None
    if new == AggregateState.nominal and previous != AggregateState.nominal:
        return "power_restored"
    if previous == AggregateState.nominal and new == AggregateState.degraded:
        return "power_degraded"
    if new == AggregateState.out:
        return "power_out"
    return None


def alert_subject_body(kind: AlertKind) -> tuple[str, str]:
    subjects = {
        "power_degraded": "Power degraded",
        "power_out": "Power out",
        "power_restored": "Power restored",
    }
    bodies = {
        "power_degraded": "One utility sense path is no longer OK.",
        "power_out": "Both utility sense paths are not OK.",
        "power_restored": "Both utility sense paths are OK again.",
    }
    return subjects[kind], bodies[kind]


@dataclass
class StateRuntime:
    previous: AggregateState | None
    baseline_done: bool

    def __init__(self) -> None:
        self.previous = None
        self.baseline_done = False


@dataclass(frozen=True)
class StepResult:
    state: AggregateState
    transitioned: bool
    alert_kind: AlertKind | None


def process_stable_sample(
    runtime: StateRuntime,
    a_ok: bool,
    b_ok: bool,
) -> StepResult:
    """Apply one debounced (stable) sample. Returns state and whether aggregate changed."""
    new_state = classify(a_ok, b_ok)

    if not runtime.baseline_done:
        runtime.previous = new_state
        runtime.baseline_done = True
        return StepResult(new_state, False, None)

    old = runtime.previous
    assert old is not None
    if new_state == old:
        return StepResult(new_state, False, None)

    kind = alert_for_transition(old, new_state)
    runtime.previous = new_state
    return StepResult(new_state, True, kind)
