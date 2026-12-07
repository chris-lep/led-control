"""Per-boot snapshot of each LED's original state, used for "Reset".

The kernel has no "default" attribute, and every change made through sysfs is
lost on reboot. So the state the LEDs had when the app first ran during the
current boot is treated as the default. The snapshot lives in
``~/.cache/led-control/defaults-v2-<boot_id>.json`` (not in /run/user, because
that is wiped on logout while LED changes survive until reboot).

The snapshot also records which firmware LEDs (see quirks.py) the app has
written to, because only after a write does their reported brightness mean
anything. The firmware resets those LEDs when the machine wakes from sleep, so
each mark stores how long the machine had slept so far (CLOCK_BOOTTIME minus
CLOCK_MONOTONIC) and stops counting once it has slept again.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

from .sysfs import Led

BOOT_ID_PATH = Path("/proc/sys/kernel/random/boot_id")
FORMAT = "v2"
# Reading two clocks one after the other adds microseconds of jitter; no real
# sleep is this short.
SLEEP_TOLERANCE = 1.0


@dataclass(frozen=True)
class LedDefault:
    trigger: str
    brightness: int


def boot_id(path: Path = BOOT_ID_PATH) -> str:
    return path.read_text().strip()


def slept_seconds() -> float:
    """Total time the machine has been suspended or hibernated since boot."""
    # Monotonic first: the time between the two reads then adds to the result
    # instead of making it slightly negative on a machine that never slept.
    monotonic = time.clock_gettime(time.CLOCK_MONOTONIC)
    return time.clock_gettime(time.CLOCK_BOOTTIME) - monotonic


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "led-control"


def of(led: Led) -> LedDefault:
    return LedDefault(trigger=led.active_trigger, brightness=led.brightness)


class DefaultsStore:
    def __init__(
        self, directory: Path, boot: str, slept: Callable[[], float] = slept_seconds
    ) -> None:
        self.path = directory / f"defaults-{FORMAT}-{boot}.json"
        self._slept = slept
        self._defaults: dict[str, LedDefault] = {}
        # Firmware LED name -> slept_seconds() at the app's last write to it.
        self._touched: dict[str, float] = {}

    def get(self, name: str) -> LedDefault | None:
        return self._defaults.get(name)

    def load(self, leds: Iterable[Led]) -> None:
        """Load this boot's snapshot, adding any LED not seen before.

        Snapshots from earlier boots (or older formats) are deleted.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for old in self.path.parent.glob("defaults-*.json"):
            if old != self.path:
                old.unlink(missing_ok=True)
        try:
            raw = json.loads(self.path.read_text())
            self._defaults = {n: LedDefault(**d) for n, d in raw["defaults"].items()}
            touched = raw.get("touched", {})
            if isinstance(touched, list):  # before marks expired on sleep
                touched = dict.fromkeys(touched, 0.0)
            self._touched = {n: float(t) for n, t in touched.items()}
        except (
            FileNotFoundError,
            json.JSONDecodeError,
            TypeError,
            ValueError,
            KeyError,
            AttributeError,
        ):
            self._defaults, self._touched = {}, {}
        new = {led.name: of(led) for led in leds if led.name not in self._defaults}
        if new or not self.path.exists():
            self._defaults.update(new)
            self._save()

    def capture(self, leds: Iterable[Led]) -> None:
        """Replace the snapshot with the current state."""
        self._defaults = {led.name: of(led) for led in leds}
        self._save()

    def mark_touched(self, name: str) -> None:
        if not self.is_touched(name):
            self._touched[name] = self._slept()
            self._save()

    def is_touched(self, name: str) -> bool:
        """True if the app wrote to ``name`` and the machine hasn't slept since."""
        mark = self._touched.get(name)
        return mark is not None and self._slept() - mark <= SLEEP_TOLERANCE

    def _save(self) -> None:
        data = {
            "defaults": {name: asdict(d) for name, d in sorted(self._defaults.items())},
            "touched": dict(sorted(self._touched.items())),
        }
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n")
        tmp.replace(self.path)


def restore_ops(default: LedDefault) -> list[tuple[str, str]]:
    """The (attribute, value) writes that bring an LED back to ``default``.

    The trigger goes first: switching triggers resets brightness. Brightness is
    only restored for "none", since any other trigger drives it on its own.
    """
    ops = [("trigger", default.trigger)]
    if default.trigger == "none":
        ops.append(("brightness", str(default.brightness)))
    return ops
