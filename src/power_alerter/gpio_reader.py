from __future__ import annotations

import logging
from typing import Protocol

from power_alerter.config import PullKind, Settings

_log = logging.getLogger(__name__)


class PinReader(Protocol):
    def read_raw(self) -> tuple[int, int]:
        """Return BCM line levels as 0 (low) or 1 (high)."""

    def close(self) -> None: ...


def raw_to_ok(level: int, active_high: bool) -> bool:
    if active_high:
        return level == 1
    return level == 0


def _pull_arg(pull: PullKind) -> bool | None:
    if pull == "up":
        return True
    if pull == "down":
        return False
    return None


class GpioPinReader:
    """Reads two BCM pins via gpiozero."""

    def __init__(self, settings: Settings) -> None:
        from gpiozero import Device, DigitalInputDevice
        from gpiozero.pins.mock import MockFactory

        if settings.use_mock_gpio:
            Device.pin_factory = MockFactory()
            _log.warning("USE_MOCK_GPIO=1: using gpiozero MockFactory (not real hardware).")

        pull = _pull_arg(settings.pull)
        self._a = DigitalInputDevice(settings.gpio_a_bcm, pull_up=pull)
        self._b = DigitalInputDevice(settings.gpio_b_bcm, pull_up=pull)

    def read_raw(self) -> tuple[int, int]:
        return int(self._a.value), int(self._b.value)

    def close(self) -> None:
        self._a.close()
        self._b.close()


def create_pin_reader(settings: Settings) -> PinReader:
    return GpioPinReader(settings)


class Debouncer:
    """Emits a new stable (ra, rb) only after it is unchanged for debounce_s."""

    def __init__(self, debounce_s: float) -> None:
        self._debounce_s = debounce_s
        self._candidate: tuple[int, int] | None = None
        self._candidate_since: float | None = None
        self._stable: tuple[int, int] | None = None

    def push(self, raw: tuple[int, int], now: float) -> tuple[int, int] | None:
        if self._candidate is None or raw != self._candidate:
            self._candidate = raw
            self._candidate_since = now
            return None
        assert self._candidate_since is not None
        if now - self._candidate_since < self._debounce_s:
            return None
        if self._stable == raw:
            return None
        self._stable = raw
        return raw
