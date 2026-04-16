from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal


def _env_bool(key: str, default: bool) -> bool:
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _env_int(key: str, default: int) -> int:
    raw = os.environ.get(key)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


PullKind = Literal["up", "down", "none"]


@dataclass(frozen=True)
class Settings:
    gpio_a_bcm: int
    gpio_b_bcm: int
    active_high: bool
    pull: PullKind
    debounce_ms: int
    sample_ms: int
    quiet_seconds_after_boot: int
    host: str
    port: int
    use_mock_gpio: bool

    @staticmethod
    def from_env() -> Settings:
        pull_raw = (os.environ.get("GPIO_PULL") or "up").strip().lower()
        if pull_raw not in ("up", "down", "none"):
            raise ValueError("GPIO_PULL must be one of: up, down, none")

        return Settings(
            gpio_a_bcm=_env_int("GPIO_A_BCM", 17),
            gpio_b_bcm=_env_int("GPIO_B_BCM", 27),
            active_high=_env_bool("ACTIVE_HIGH", True),
            pull=pull_raw,  # type: ignore[assignment]
            debounce_ms=max(1, _env_int("DEBOUNCE_MS", 100)),
            sample_ms=max(1, _env_int("SAMPLE_MS", 50)),
            quiet_seconds_after_boot=max(0, _env_int("QUIET_SECONDS_AFTER_BOOT", 0)),
            host=os.environ.get("HOST", "0.0.0.0"),
            port=_env_int("PORT", 8080),
            use_mock_gpio=_env_bool("USE_MOCK_GPIO", False),
        )
