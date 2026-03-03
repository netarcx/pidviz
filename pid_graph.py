import time
import tkinter as tk
from collections import deque

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


class PIDGraph(tk.Frame):
    WINDOW_SECONDS = 10.0
    UPDATE_MS = 50  # ~20Hz

    def __init__(self, parent, nt_connection, **kwargs):
        super().__init__(parent, **kwargs)
        self._nt = nt_connection
        self._setpoint_key = ""
        self._actual_key = ""
        self._y_label = "Value"

        self._times: deque[float] = deque()
        self._setpoints: deque[float] = deque()
        self._actuals: deque[float] = deque()
        self._start_time = time.time()

        self._fig = Figure(figsize=(8, 3), dpi=100)
        self._ax = self._fig.add_subplot(111)
        self._fig.subplots_adjust(left=0.1, right=0.95, top=0.95, bottom=0.15)

        self._canvas = FigureCanvasTkAgg(self._fig, master=self)
        self._canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        btn_frame = tk.Frame(self)
        btn_frame.pack(fill=tk.X)
        tk.Button(btn_frame, text="Clear Graph", command=self.clear).pack(side=tk.RIGHT, padx=5, pady=2)

        self._setup_plot()
        self._update_loop()

    def _setup_plot(self):
        self._ax.set_xlabel("Time (s)")
        self._ax.set_ylabel(self._y_label)
        self._line_sp, = self._ax.plot([], [], "r--", label="Setpoint", linewidth=1.5)
        self._line_act, = self._ax.plot([], [], "b-", label="Actual", linewidth=1.5)
        self._ax.legend(loc="upper left", fontsize=8)
        self._ax.grid(True, alpha=0.3)

    def set_keys(self, setpoint_key: str, actual_key: str, y_label: str):
        self._setpoint_key = setpoint_key
        self._actual_key = actual_key
        self._y_label = y_label
        self._ax.set_ylabel(y_label)

        if self._nt.connected:
            self._nt.subscribe_value(setpoint_key)
            self._nt.subscribe_value(actual_key)

        self.clear()

    def clear(self):
        self._times.clear()
        self._setpoints.clear()
        self._actuals.clear()
        self._start_time = time.time()

    def _update_loop(self):
        now = time.time()
        elapsed = now - self._start_time

        if self._setpoint_key and self._actual_key and self._nt.connected:
            sp = self._nt.get_value(self._setpoint_key)
            act = self._nt.get_value(self._actual_key)

            self._times.append(elapsed)
            self._setpoints.append(sp)
            self._actuals.append(act)

            cutoff = elapsed - self.WINDOW_SECONDS
            while self._times and self._times[0] < cutoff:
                self._times.popleft()
                self._setpoints.popleft()
                self._actuals.popleft()

        times = list(self._times)
        if times:
            self._line_sp.set_data(times, list(self._setpoints))
            self._line_act.set_data(times, list(self._actuals))
            self._ax.set_xlim(max(0, elapsed - self.WINDOW_SECONDS), elapsed + 0.5)

            all_vals = list(self._setpoints) + list(self._actuals)
            if all_vals:
                ymin, ymax = min(all_vals), max(all_vals)
                margin = max(abs(ymax - ymin) * 0.1, 1.0)
                self._ax.set_ylim(ymin - margin, ymax + margin)
        else:
            self._line_sp.set_data([], [])
            self._line_act.set_data([], [])
            self._ax.set_xlim(0, self.WINDOW_SECONDS)
            self._ax.set_ylim(-1, 1)

        self._canvas.draw_idle()
        self.after(self.UPDATE_MS, self._update_loop)
