import tkinter as tk
from tkinter import ttk

from nt_connection import NTConnection
from subsystems import SUBSYSTEMS, GAIN_KEYS
from pid_graph import PIDGraph
from autotune import RelayAutoTuner, AutoTuneState


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FRC PID Tuner")
        self.geometry("900x950")
        self.minsize(800, 750)

        self._nt = NTConnection()
        self._current_subsystem = "Launcher"
        self._gain_vars: dict[str, tk.DoubleVar] = {}
        self._gain_scales: dict[str, tk.Scale] = {}
        self._gain_entries: dict[str, tk.Entry] = {}
        self._updating_from_slider = False

        # Key selection vars
        self._setpoint_key_var = tk.StringVar()
        self._actual_key_var = tk.StringVar()

        # Auto-tune state
        self._autotuner: RelayAutoTuner | None = None
        self._autotune_poll_id = None

        self._build_connection_bar()
        self._build_subsystem_selector()
        self._build_nt_path_config()
        self._build_key_selector()
        self._build_pid_controls()
        self._build_tuning_guide()
        self._build_autotune_panel()
        self._build_graph()
        self._load_subsystem("Launcher")
        self._poll_connection_status()

    # ── Connection Bar ──────────────────────────────────────────────

    def _build_connection_bar(self):
        frame = ttk.LabelFrame(self, text="Connection", padding=5)
        frame.pack(fill=tk.X, padx=10, pady=(10, 5))

        ttk.Label(frame, text="Team #:").pack(side=tk.LEFT, padx=(0, 5))
        self._team_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self._team_var, width=8).pack(side=tk.LEFT)

        ttk.Label(frame, text="  IP Override:").pack(side=tk.LEFT, padx=(10, 5))
        self._ip_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self._ip_var, width=16).pack(side=tk.LEFT)

        self._connect_btn = ttk.Button(frame, text="Connect", command=self._toggle_connection)
        self._connect_btn.pack(side=tk.LEFT, padx=10)

        self._status_label = ttk.Label(frame, text="  Disconnected", foreground="red")
        self._status_label.pack(side=tk.LEFT, padx=5)

        self._robot_status_label = ttk.Label(frame, text="", foreground="gray")
        self._robot_status_label.pack(side=tk.RIGHT, padx=5)

    def _toggle_connection(self):
        if self._nt.connected:
            self._stop_autotune_if_running()
            self._nt.disconnect()
            self._connect_btn.configure(text="Connect")
            self._status_label.configure(text="  Disconnected", foreground="red")
            self._robot_status_label.configure(text="")
        else:
            ip = self._ip_var.get().strip()
            team_str = self._team_var.get().strip()
            team = int(team_str) if team_str.isdigit() else 0

            if not ip and team == 0:
                self._status_label.configure(text="  Enter team # or IP", foreground="orange")
                return

            self._nt.connect(team_number=team, ip=ip)
            self._connect_btn.configure(text="Disconnect")
            self._status_label.configure(text="  Client started...", foreground="orange")
            self._push_all_gains()
            self._setup_subscriptions()

    def _poll_connection_status(self):
        if self._nt.connected:
            if self._nt.is_robot_connected():
                self._robot_status_label.configure(text="Robot connected", foreground="green")
            else:
                self._robot_status_label.configure(text="Waiting for robot...", foreground="orange")
        self.after(500, self._poll_connection_status)

    # ── Subsystem Selector ──────────────────────────────────────────

    def _build_subsystem_selector(self):
        frame = ttk.LabelFrame(self, text="Subsystem", padding=5)
        frame.pack(fill=tk.X, padx=10, pady=5)

        self._subsystem_var = tk.StringVar(value="Launcher")
        for name in SUBSYSTEMS:
            ttk.Radiobutton(
                frame, text=name, variable=self._subsystem_var,
                value=name, command=self._on_subsystem_change,
            ).pack(side=tk.LEFT, padx=10)

    def _on_subsystem_change(self):
        name = self._subsystem_var.get()
        if name != self._current_subsystem:
            self._load_subsystem(name)

    # ── NT Path Config ──────────────────────────────────────────────

    def _build_nt_path_config(self):
        frame = ttk.LabelFrame(self, text="NT Key Prefix", padding=5)
        frame.pack(fill=tk.X, padx=10, pady=5)

        self._prefix_var = tk.StringVar()
        self._prefix_entry = ttk.Entry(frame, textvariable=self._prefix_var, width=40)
        self._prefix_entry.pack(side=tk.LEFT, padx=5)

        ttk.Button(frame, text="Apply", command=self._apply_prefix).pack(side=tk.LEFT, padx=5)

        ttk.Label(frame, text="(Keys: <prefix>kP, kI, kD, kS, kV, kA, kG, setpoint, actual)",
                  foreground="gray").pack(side=tk.LEFT, padx=10)

    def _apply_prefix(self):
        prefix = self._prefix_var.get()
        self._setpoint_key_var.set(f"{prefix}setpoint")
        self._actual_key_var.set(f"{prefix}actual")
        self._nt.clear_publishers()
        self._nt.clear_subscriptions()
        self._push_all_gains()
        self._setup_subscriptions()

    # ── NT Key Selection ────────────────────────────────────────────

    def _build_key_selector(self):
        frame = ttk.LabelFrame(self, text="NT Key Selection", padding=5)
        frame.pack(fill=tk.X, padx=10, pady=5)

        row1 = ttk.Frame(frame)
        row1.pack(fill=tk.X, pady=2)

        ttk.Label(row1, text="Setpoint Key:").pack(side=tk.LEFT, padx=(0, 5))
        self._sp_combo = ttk.Combobox(row1, textvariable=self._setpoint_key_var, width=35)
        self._sp_combo.pack(side=tk.LEFT, padx=5)

        ttk.Label(row1, text="Actual Key:").pack(side=tk.LEFT, padx=(15, 5))
        self._act_combo = ttk.Combobox(row1, textvariable=self._actual_key_var, width=35)
        self._act_combo.pack(side=tk.LEFT, padx=5)

        row2 = ttk.Frame(frame)
        row2.pack(fill=tk.X, pady=2)

        ttk.Button(row2, text="Refresh Topics", command=self._refresh_topics).pack(side=tk.LEFT, padx=5)
        ttk.Button(row2, text="Apply Keys", command=self._apply_keys).pack(side=tk.LEFT, padx=5)

        self._topics_status_label = ttk.Label(row2, text="", foreground="gray")
        self._topics_status_label.pack(side=tk.LEFT, padx=10)

    def _refresh_topics(self):
        if not self._nt.connected:
            self._topics_status_label.configure(text="Not connected", foreground="red")
            return
        topics = self._nt.get_topic_names()
        self._sp_combo["values"] = topics
        self._act_combo["values"] = topics
        self._topics_status_label.configure(
            text=f"{len(topics)} double topic(s) found", foreground="green" if topics else "orange"
        )

    def _apply_keys(self):
        self._nt.clear_subscriptions()
        self._setup_subscriptions()

    # ── PID Controls ────────────────────────────────────────────────

    def _build_pid_controls(self):
        self._pid_frame = ttk.LabelFrame(self, text="PID Gains", padding=10)
        self._pid_frame.pack(fill=tk.X, padx=10, pady=5)

        for gain in GAIN_KEYS:
            row = ttk.Frame(self._pid_frame)
            row.pack(fill=tk.X, pady=2)

            ttk.Label(row, text=f"{gain}:", width=4).pack(side=tk.LEFT)

            var = tk.DoubleVar(value=0.0)
            self._gain_vars[gain] = var

            scale = tk.Scale(
                row, variable=var, orient=tk.HORIZONTAL,
                from_=0, to=1, resolution=0.001,
                length=400, showvalue=False,
                command=lambda val, g=gain: self._on_slider_change(g),
            )
            scale.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
            self._gain_scales[gain] = scale

            entry = ttk.Entry(row, width=12)
            entry.pack(side=tk.LEFT, padx=5)
            entry.bind("<Return>", lambda e, g=gain: self._on_entry_change(g))
            entry.bind("<FocusOut>", lambda e, g=gain: self._on_entry_change(g))
            self._gain_entries[gain] = entry

    def _on_slider_change(self, gain: str):
        value = self._gain_vars[gain].get()
        entry = self._gain_entries[gain]
        entry.delete(0, tk.END)
        entry.insert(0, f"{value:.6f}")
        self._publish_gain(gain, value)

    def _on_entry_change(self, gain: str):
        entry = self._gain_entries[gain]
        try:
            value = float(entry.get())
        except ValueError:
            return
        self._gain_vars[gain].set(value)
        self._publish_gain(gain, value)

    def _publish_gain(self, gain: str, value: float):
        if self._nt.connected:
            prefix = self._prefix_var.get()
            self._nt.publish_gain(f"{prefix}{gain}", value)

    def _push_all_gains(self):
        for gain in GAIN_KEYS:
            self._publish_gain(gain, self._gain_vars[gain].get())

    def _setup_subscriptions(self):
        if self._nt.connected:
            sp_key = self._setpoint_key_var.get()
            act_key = self._actual_key_var.get()
            if sp_key:
                self._nt.subscribe_value(sp_key)
            if act_key:
                self._nt.subscribe_value(act_key)
            cfg = SUBSYSTEMS[self._current_subsystem]
            self._graph.set_keys(sp_key, act_key, cfg.graph_label)

    # ── Tuning Guide ────────────────────────────────────────────────

    def _build_tuning_guide(self):
        frame = ttk.LabelFrame(self, text="Tuning Guide", padding=5)
        frame.pack(fill=tk.X, padx=10, pady=5)

        self._tips_text = tk.Text(frame, height=14, wrap=tk.WORD, state=tk.DISABLED,
                                  font=("TkDefaultFont", 9))
        scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self._tips_text.yview)
        self._tips_text.configure(yscrollcommand=scrollbar.set)
        self._tips_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    # ── Auto-Tune Panel ─────────────────────────────────────────────

    def _build_autotune_panel(self):
        frame = ttk.LabelFrame(self, text="Auto-Tune (Ziegler-Nichols Relay)", padding=5)
        frame.pack(fill=tk.X, padx=10, pady=5)

        # Config row
        config_row = ttk.Frame(frame)
        config_row.pack(fill=tk.X, pady=2)

        ttk.Label(config_row, text="Output Key:").pack(side=tk.LEFT, padx=(0, 3))
        self._at_output_key_var = tk.StringVar()
        ttk.Entry(config_row, textvariable=self._at_output_key_var, width=25).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(config_row, text="Amplitude:").pack(side=tk.LEFT, padx=(0, 3))
        self._at_amplitude_var = tk.StringVar(value="0.3")
        ttk.Entry(config_row, textvariable=self._at_amplitude_var, width=8).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(config_row, text="Setpoint:").pack(side=tk.LEFT, padx=(0, 3))
        self._at_setpoint_var = tk.StringVar(value="0.0")
        ttk.Entry(config_row, textvariable=self._at_setpoint_var, width=8).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(config_row, text="Hysteresis:").pack(side=tk.LEFT, padx=(0, 3))
        self._at_hysteresis_var = tk.StringVar(value="0.0")
        ttk.Entry(config_row, textvariable=self._at_hysteresis_var, width=8).pack(side=tk.LEFT)

        # Control row
        ctrl_row = ttk.Frame(frame)
        ctrl_row.pack(fill=tk.X, pady=2)

        self._at_start_btn = ttk.Button(ctrl_row, text="Start Auto-Tune", command=self._start_autotune)
        self._at_start_btn.pack(side=tk.LEFT, padx=5)

        self._at_stop_btn = ttk.Button(ctrl_row, text="Stop", command=self._stop_autotune, state=tk.DISABLED)
        self._at_stop_btn.pack(side=tk.LEFT, padx=5)

        self._at_status_label = ttk.Label(ctrl_row, text="Status: Idle", foreground="gray")
        self._at_status_label.pack(side=tk.LEFT, padx=10)

        # Results row (hidden initially)
        self._at_results_frame = ttk.Frame(frame)

        self._at_results_label = ttk.Label(self._at_results_frame, text="", foreground="blue")
        self._at_results_label.pack(side=tk.LEFT, padx=5)

        ttk.Button(self._at_results_frame, text="Apply Gains", command=self._apply_autotune_gains).pack(
            side=tk.LEFT, padx=5)
        ttk.Button(self._at_results_frame, text="Dismiss", command=self._dismiss_autotune_results).pack(
            side=tk.LEFT, padx=5)

    def _start_autotune(self):
        if not self._nt.connected:
            self._at_status_label.configure(text="Status: Not connected", foreground="red")
            return

        output_key = self._at_output_key_var.get().strip()
        if not output_key:
            self._at_status_label.configure(text="Status: Enter output key", foreground="red")
            return

        actual_key = self._actual_key_var.get().strip()
        if not actual_key:
            self._at_status_label.configure(text="Status: No actual key set", foreground="red")
            return

        try:
            amplitude = float(self._at_amplitude_var.get())
            setpoint = float(self._at_setpoint_var.get())
            hysteresis = float(self._at_hysteresis_var.get())
        except ValueError:
            self._at_status_label.configure(text="Status: Invalid parameters", foreground="red")
            return

        self._autotuner = RelayAutoTuner(setpoint=setpoint, amplitude=amplitude, hysteresis=hysteresis)
        self._autotuner.start()

        self._at_start_btn.configure(state=tk.DISABLED)
        self._at_stop_btn.configure(state=tk.NORMAL)
        self._at_results_frame.pack_forget()
        self._at_status_label.configure(text="Status: Starting...", foreground="orange")

        self._autotune_poll()

    def _stop_autotune(self):
        if self._autotuner:
            self._autotuner.stop()
        self._safe_zero_output()
        self._finish_autotune_ui("Status: Stopped", "gray")

    def _autotune_poll(self):
        if not self._autotuner or self._autotuner.state == AutoTuneState.IDLE:
            return

        actual_key = self._actual_key_var.get()
        actual = self._nt.get_value(actual_key)
        status = self._autotuner.tick(actual)

        # Publish relay output
        output_key = self._at_output_key_var.get().strip()
        if output_key and self._nt.connected:
            self._nt.publish_gain(output_key, status.output)

        self._at_status_label.configure(text=f"Status: {status.message}", foreground="orange")

        if status.state == AutoTuneState.DONE:
            self._safe_zero_output()
            self._on_autotune_done(status)
            return

        if status.state == AutoTuneState.FAILED:
            self._safe_zero_output()
            self._finish_autotune_ui(f"Status: {status.message}", "red")
            return

        self._autotune_poll_id = self.after(50, self._autotune_poll)

    def _on_autotune_done(self, status):
        r = status.result
        self._at_results_label.configure(
            text=f"Ku={r.ku:.4f}  Tu={r.tu:.4f}s  |  kP={r.kp:.6f}  kI={r.ki:.6f}  kD={r.kd:.6f}"
        )
        self._at_results_frame.pack(fill=tk.X, pady=2)
        self._finish_autotune_ui("Status: Complete!", "green")
        self._last_autotune_result = r

    def _apply_autotune_gains(self):
        r = getattr(self, "_last_autotune_result", None)
        if not r:
            return

        gain_map = {"kP": r.kp, "kI": r.ki, "kD": r.kd}
        for gain, value in gain_map.items():
            self._gain_vars[gain].set(value)
            entry = self._gain_entries[gain]
            entry.delete(0, tk.END)
            entry.insert(0, f"{value:.6f}")
            self._publish_gain(gain, value)

    def _dismiss_autotune_results(self):
        self._at_results_frame.pack_forget()

    def _finish_autotune_ui(self, status_text: str, color: str):
        self._at_status_label.configure(text=status_text, foreground=color)
        self._at_start_btn.configure(state=tk.NORMAL)
        self._at_stop_btn.configure(state=tk.DISABLED)
        if self._autotune_poll_id:
            self.after_cancel(self._autotune_poll_id)
            self._autotune_poll_id = None

    def _stop_autotune_if_running(self):
        if self._autotuner and self._autotuner.state not in (AutoTuneState.IDLE, AutoTuneState.DONE, AutoTuneState.FAILED):
            self._stop_autotune()

    def _safe_zero_output(self):
        output_key = self._at_output_key_var.get().strip()
        if output_key and self._nt.connected:
            self._nt.publish_gain(output_key, 0.0)

    # ── Graph ───────────────────────────────────────────────────────

    def _build_graph(self):
        frame = ttk.LabelFrame(self, text="Real-Time Graph", padding=5)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(5, 10))

        self._graph = PIDGraph(frame, self._nt)
        self._graph.pack(fill=tk.BOTH, expand=True)

    # ── Subsystem Loading ───────────────────────────────────────────

    def _load_subsystem(self, name: str):
        self._stop_autotune_if_running()
        self._current_subsystem = name
        cfg = SUBSYSTEMS[name]

        self._prefix_var.set(cfg.nt_prefix)
        self._setpoint_key_var.set(f"{cfg.nt_prefix}setpoint")
        self._actual_key_var.set(f"{cfg.nt_prefix}actual")
        self._at_output_key_var.set(f"{cfg.nt_prefix}tuning_output")

        for gain in GAIN_KEYS:
            default = getattr(cfg.defaults, gain)
            self._gain_vars[gain].set(default)

            lo, hi, res = cfg.gain_ranges[gain]
            scale = self._gain_scales[gain]
            scale.configure(from_=lo, to=hi, resolution=res)

            entry = self._gain_entries[gain]
            entry.delete(0, tk.END)
            entry.insert(0, f"{default:.6f}")

        self._tips_text.configure(state=tk.NORMAL)
        self._tips_text.delete("1.0", tk.END)
        self._tips_text.insert("1.0", cfg.tuning_tips)
        self._tips_text.configure(state=tk.DISABLED)

        self._nt.clear_subscriptions()
        self._nt.clear_publishers()

        sp_key = self._setpoint_key_var.get()
        act_key = self._actual_key_var.get()
        self._graph.set_keys(sp_key, act_key, cfg.graph_label)

        if self._nt.connected:
            self._push_all_gains()
            self._setup_subscriptions()


if __name__ == "__main__":
    app = App()
    app.mainloop()
