import math
import time
from dataclasses import dataclass
from enum import Enum, auto


class AutoTuneState(Enum):
    IDLE = auto()
    WAITING_STABLE = auto()
    RELAYING = auto()
    DONE = auto()
    FAILED = auto()


@dataclass
class AutoTuneResult:
    ku: float = 0.0
    tu: float = 0.0
    kp: float = 0.0
    ki: float = 0.0
    kd: float = 0.0


@dataclass
class AutoTuneStatus:
    state: AutoTuneState
    output: float = 0.0
    message: str = ""
    result: AutoTuneResult | None = None


class RelayAutoTuner:
    """Ziegler-Nichols relay auto-tuner.

    Purely algorithmic — no tkinter or ntcore imports.
    Call tick(actual) every ~50ms. It returns the current status
    including the relay output to publish.
    """

    REQUIRED_CYCLES = 3
    TIMEOUT_S = 60.0
    STABLE_WAIT_S = 2.0

    def __init__(self, setpoint: float, amplitude: float, hysteresis: float = 0.0):
        self._setpoint = setpoint
        self._amplitude = amplitude
        self._hysteresis = hysteresis

        self._state = AutoTuneState.IDLE
        self._start_time = 0.0
        self._stable_start = 0.0
        self._output = 0.0

        # Relay tracking
        self._relay_positive = True
        self._half_periods: list[float] = []
        self._peak_amplitudes: list[float] = []
        self._last_crossing_time = 0.0
        self._peak_value = 0.0
        self._cycles_completed = 0

    @property
    def state(self) -> AutoTuneState:
        return self._state

    def start(self):
        self._state = AutoTuneState.WAITING_STABLE
        self._start_time = time.time()
        self._stable_start = time.time()
        self._output = 0.0
        self._relay_positive = True
        self._half_periods.clear()
        self._peak_amplitudes.clear()
        self._last_crossing_time = 0.0
        self._peak_value = 0.0
        self._cycles_completed = 0

    def stop(self):
        self._state = AutoTuneState.IDLE
        self._output = 0.0

    def tick(self, actual: float) -> AutoTuneStatus:
        now = time.time()

        if self._state == AutoTuneState.IDLE:
            return AutoTuneStatus(self._state, 0.0, "Idle")

        if self._state in (AutoTuneState.DONE, AutoTuneState.FAILED):
            return AutoTuneStatus(self._state, 0.0, "Complete" if self._state == AutoTuneState.DONE else "Failed")

        # Timeout check
        if now - self._start_time > self.TIMEOUT_S:
            self._state = AutoTuneState.FAILED
            self._output = 0.0
            return AutoTuneStatus(self._state, 0.0, "Timed out after 60s")

        if self._state == AutoTuneState.WAITING_STABLE:
            return self._tick_waiting(actual, now)

        if self._state == AutoTuneState.RELAYING:
            return self._tick_relaying(actual, now)

        return AutoTuneStatus(self._state, 0.0)

    def _tick_waiting(self, actual: float, now: float) -> AutoTuneStatus:
        elapsed = now - self._stable_start
        if elapsed >= self.STABLE_WAIT_S:
            self._state = AutoTuneState.RELAYING
            self._relay_positive = True
            self._output = self._amplitude
            self._last_crossing_time = now
            self._peak_value = 0.0
            return AutoTuneStatus(self._state, self._output, "Relay engaged")

        return AutoTuneStatus(self._state, 0.0, f"Stabilizing... {elapsed:.1f}/{self.STABLE_WAIT_S:.1f}s")

    def _tick_relaying(self, actual: float, now: float) -> AutoTuneStatus:
        error = actual - self._setpoint

        # Track peak amplitude in current half-period
        deviation = abs(error)
        if deviation > abs(self._peak_value):
            self._peak_value = deviation

        # Detect zero-crossing with hysteresis
        crossed = False
        if self._relay_positive and error > self._hysteresis:
            crossed = True
        elif not self._relay_positive and error < -self._hysteresis:
            crossed = True

        if crossed:
            # Record half-period
            if self._last_crossing_time > 0:
                half_period = now - self._last_crossing_time
                if half_period > 0.01:  # ignore spurious crossings
                    self._half_periods.append(half_period)
                    self._peak_amplitudes.append(self._peak_value)

            self._last_crossing_time = now
            self._peak_value = 0.0
            self._relay_positive = not self._relay_positive
            self._output = self._amplitude if self._relay_positive else -self._amplitude

            # Count full cycles (2 half-periods = 1 cycle)
            self._cycles_completed = len(self._half_periods) // 2

            if self._cycles_completed >= self.REQUIRED_CYCLES:
                self._output = 0.0
                result = self._compute_result()
                if result:
                    self._state = AutoTuneState.DONE
                    return AutoTuneStatus(self._state, 0.0, "Auto-tune complete", result)
                else:
                    self._state = AutoTuneState.FAILED
                    return AutoTuneStatus(self._state, 0.0, "Failed to compute gains")

        msg = f"Relaying... {self._cycles_completed}/{self.REQUIRED_CYCLES} cycles"
        return AutoTuneStatus(self._state, self._output, msg)

    def _compute_result(self) -> AutoTuneResult | None:
        if len(self._half_periods) < self.REQUIRED_CYCLES * 2:
            return None

        # Use the last N cycles for averaging (skip first which may be transient)
        n = self.REQUIRED_CYCLES * 2
        recent_halves = self._half_periods[-n:]
        recent_peaks = self._peak_amplitudes[-n:]

        tu = sum(recent_halves) / len(recent_halves) * 2  # full period = 2 half-periods
        avg_amplitude = sum(recent_peaks) / len(recent_peaks)

        if avg_amplitude < 1e-9:
            return None

        # Ultimate gain: Ku = 4d / (pi * a)
        # where d = relay amplitude, a = oscillation amplitude
        ku = (4 * self._amplitude) / (math.pi * avg_amplitude)

        # Ziegler-Nichols PID formulas
        kp = 0.6 * ku
        ki = 2 * kp / tu if tu > 0 else 0.0
        kd = kp * tu / 8

        return AutoTuneResult(ku=ku, tu=tu, kp=kp, ki=ki, kd=kd)
