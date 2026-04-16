from __future__ import annotations

import logging
import threading
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

from power_alerter.config import Settings
from power_alerter.gpio_reader import Debouncer, create_pin_reader, raw_to_ok
from power_alerter.notify import notify
from power_alerter.state_machine import (
    AggregateState,
    StateRuntime,
    alert_subject_body,
    process_stable_sample,
)

_log = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class StatusSnapshot:
    a_ok: bool
    b_ok: bool
    state: str
    raw_a: int
    raw_b: int
    last_transition: str | None
    last_alert: dict[str, Any] | None
    uptime_s: float


@dataclass
class StatusStore:
    settings: Settings
    lock: threading.Lock = field(default_factory=threading.Lock)
    snapshot: StatusSnapshot = field(
        default_factory=lambda: StatusSnapshot(
            a_ok=True,
            b_ok=True,
            state=AggregateState.nominal.value,
            raw_a=1,
            raw_b=1,
            last_transition=None,
            last_alert=None,
            uptime_s=0.0,
        )
    )
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run_loop, name="gpio-poller", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None

    def _run_loop(self) -> None:
        boot_mono = time.monotonic()
        reader = create_pin_reader(self.settings)
        debouncer = Debouncer(self.settings.debounce_ms / 1000.0)
        runtime = StateRuntime()
        sample_s = self.settings.sample_ms / 1000.0

        try:
            while not self._stop.is_set():
                now = time.monotonic()
                ra, rb = reader.read_raw()
                stable = debouncer.push((ra, rb), now)
                boot_elapsed_s = now - boot_mono
                in_quiet = boot_elapsed_s < float(self.settings.quiet_seconds_after_boot)

                if stable is not None:
                    a_ok = raw_to_ok(stable[0], self.settings.active_high)
                    b_ok = raw_to_ok(stable[1], self.settings.active_high)
                    step = process_stable_sample(runtime, a_ok, b_ok)

                    last_alert_update: dict[str, Any] | None = None
                    if step.transitioned and step.alert_kind is not None and not in_quiet:
                        subject, body = alert_subject_body(step.alert_kind)
                        notify(subject, body)
                        last_alert_update = {"kind": step.alert_kind, "at": _utc_now_iso()}

                    with self.lock:
                        last_transition = self.snapshot.last_transition
                        if step.transitioned:
                            last_transition = _utc_now_iso()
                        last_alert = (
                            last_alert_update
                            if last_alert_update is not None
                            else self.snapshot.last_alert
                        )
                        self.snapshot = StatusSnapshot(
                            a_ok=a_ok,
                            b_ok=b_ok,
                            state=step.state.value,
                            raw_a=stable[0],
                            raw_b=stable[1],
                            last_transition=last_transition,
                            last_alert=last_alert,
                            uptime_s=time.monotonic() - boot_mono,
                        )
                else:
                    with self.lock:
                        s = self.snapshot
                        self.snapshot = StatusSnapshot(
                            a_ok=s.a_ok,
                            b_ok=s.b_ok,
                            state=s.state,
                            raw_a=ra,
                            raw_b=rb,
                            last_transition=s.last_transition,
                            last_alert=s.last_alert,
                            uptime_s=time.monotonic() - boot_mono,
                        )

                time.sleep(sample_s)
        finally:
            reader.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings.from_env()
    logging.basicConfig(level=logging.INFO)
    _log.info("Starting power-alerter (GPIO A=%s B=%s)", settings.gpio_a_bcm, settings.gpio_b_bcm)
    store = StatusStore(settings=settings)
    app.state.store = store
    store.start()
    yield
    store.stop()


app = FastAPI(title="power-alerter", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.get("/status")
def status(request: Request) -> dict[str, Any]:
    store: StatusStore = request.app.state.store
    with store.lock:
        s = store.snapshot
        return {
            "a_ok": s.a_ok,
            "b_ok": s.b_ok,
            "state": s.state,
            "raw_a": s.raw_a,
            "raw_b": s.raw_b,
            "last_transition": s.last_transition,
            "last_alert": s.last_alert,
            "uptime_s": round(s.uptime_s, 3),
        }


@app.get("/", response_class=PlainTextResponse)
def root(request: Request) -> str:
    store: StatusStore = request.app.state.store
    with store.lock:
        s = store.snapshot
    lines = [
        f"a_ok={s.a_ok}",
        f"b_ok={s.b_ok}",
        f"state={s.state}",
        f"raw_a={s.raw_a}",
        f"raw_b={s.raw_b}",
        f"last_transition={s.last_transition}",
        f"last_alert={s.last_alert}",
        f"uptime_s={s.uptime_s:.3f}",
    ]
    return "\n".join(lines) + "\n"
