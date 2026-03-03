from dataclasses import dataclass, field


@dataclass
class GainDefaults:
    kP: float = 0.0
    kI: float = 0.0
    kD: float = 0.0
    kS: float = 0.0
    kV: float = 0.0
    kA: float = 0.0
    kG: float = 0.0


@dataclass
class SubsystemConfig:
    name: str
    nt_prefix: str
    defaults: GainDefaults
    graph_label: str
    tuning_tips: str
    gain_ranges: dict = field(default_factory=dict)


SUBSYSTEMS = {
    "Launcher": SubsystemConfig(
        name="Launcher",
        nt_prefix="/PIDTuner/Launcher/",
        defaults=GainDefaults(kP=0.001, kI=0.0, kD=0.0, kS=0.0, kV=0.0005, kA=0.0, kG=0.0),
        graph_label="RPM",
        gain_ranges={
            "kP": (0.0, 0.01, 0.0001),
            "kI": (0.0, 0.001, 0.00001),
            "kD": (0.0, 0.01, 0.0001),
            "kS": (0.0, 0.5, 0.005),
            "kV": (0.0, 0.005, 0.00005),
            "kA": (0.0, 0.005, 0.00005),
            "kG": (0.0, 0.5, 0.005),
        },
        tuning_tips=(
            "Launcher Tuning Guide (Velocity Control — Phoenix 6)\n"
            "=====================================================\n\n"
            "Overview: Launchers (flywheels, shooters) use velocity closed-loop\n"
            "control. The goal is to reach and hold a target RPM as quickly as\n"
            "possible with minimal overshoot. Use VelocityVoltage or\n"
            "VelocityDutyCycle control requests in Phoenix 6.\n\n"
            "Phoenix 6 units: velocity is in rotations per second (rps),\n"
            "not encoder ticks. All gains are in volts (for Voltage mode)\n"
            "or duty cycle fraction (for DutyCycle mode).\n\n"

            "Step 1 — kV (velocity feed-forward)\n"
            "------------------------------------\n"
            "   - Set ALL gains to 0 first.\n"
            "   - Spin the launcher at a constant, known velocity using\n"
            "     open-loop output (DutyCycleOut or VoltageOut).\n"
            "   - Record the voltage applied and the measured velocity.\n"
            "   - kV = applied voltage / measured velocity (rps).\n"
            "   - Example: 10V at 80 rps -> kV = 10/80 = 0.125 V/rps.\n"
            "   - kV handles the bulk of the output (~90%). Without it,\n"
            "     kP must do all the work and will be very aggressive.\n\n"

            "Step 2 — kS (static friction compensation)\n"
            "-------------------------------------------\n"
            "   - kS is the voltage needed to overcome static friction\n"
            "     and just barely start the motor spinning.\n"
            "   - To find it: slowly increase open-loop voltage from 0\n"
            "     until the wheel just starts to move. That voltage is kS.\n"
            "   - Typical values: 0.1 - 0.3V for most FRC motors.\n"
            "   - Phoenix 6 automatically applies kS in the correct\n"
            "     direction based on the sign of the velocity request.\n\n"

            "Step 3 — kP (proportional correction)\n"
            "--------------------------------------\n"
            "   - With kV and kS set, the launcher should be close to\n"
            "     the target but not perfectly tracking.\n"
            "   - Slowly increase kP until the velocity tracks the\n"
            "     setpoint with minimal steady-state error.\n"
            "   - Watch the graph: if you see oscillation (the actual\n"
            "     value bouncing above and below the setpoint), kP is\n"
            "     too high — reduce it by ~20-30%.\n"
            "   - kP units: volts per rotation of error (V/rotation).\n\n"

            "Step 4 — kD (derivative damping) — optional\n"
            "--------------------------------------------\n"
            "   - If there is overshoot when the setpoint changes,\n"
            "     a small kD can help dampen the response.\n"
            "   - Start very small (1/10th of kP) and increase gradually.\n"
            "   - Too much kD amplifies sensor noise and causes jitter.\n"
            "   - For most launchers, kD is not needed if kV is accurate.\n\n"

            "Step 5 — kI (integral) — usually avoid\n"
            "------------------------------------------\n"
            "   - kV + kS + kP is usually sufficient for velocity control.\n"
            "   - kI accumulates error over time and can cause windup:\n"
            "     the motor overshoots and oscillates as the integral\n"
            "     term slowly unwinds.\n"
            "   - If you must use kI, keep it very small and consider\n"
            "     setting an IZone in Phoenix 6 to limit the error range\n"
            "     where integration is active.\n\n"

            "Step 6 — kA (acceleration feed-forward) — advanced\n"
            "---------------------------------------------------\n"
            "   - kA adds voltage proportional to the requested\n"
            "     acceleration, helping the motor spin up faster.\n"
            "   - Only useful with Motion Magic or profiled requests.\n"
            "   - For simple velocity control, leave at 0.\n\n"

            "Troubleshooting\n"
            "---------------\n"
            "   - Slow to reach setpoint: increase kV or kP.\n"
            "   - Oscillating around setpoint: reduce kP, check kD.\n"
            "   - Overshoots then settles: add small kD.\n"
            "   - Steady-state error: kV is likely wrong — re-measure.\n"
            "   - Motor stalls at low speed: increase kS."
        ),
    ),
    "Drivetrain": SubsystemConfig(
        name="Drivetrain",
        nt_prefix="/PIDTuner/Drivetrain/",
        defaults=GainDefaults(kP=0.01, kI=0.0, kD=0.0, kS=0.0, kV=0.0005, kA=0.0, kG=0.0),
        graph_label="Velocity (m/s)",
        gain_ranges={
            "kP": (0.0, 0.1, 0.001),
            "kI": (0.0, 0.01, 0.0001),
            "kD": (0.0, 0.1, 0.001),
            "kS": (0.0, 0.5, 0.005),
            "kV": (0.0, 0.01, 0.0001),
            "kA": (0.0, 0.01, 0.0001),
            "kG": (0.0, 0.5, 0.005),
        },
        tuning_tips=(
            "Drivetrain Tuning Guide (Velocity Control — Phoenix 6)\n"
            "=======================================================\n\n"
            "Overview: Drivetrain velocity control keeps each side (or\n"
            "swerve module) at a target wheel speed. This is the inner\n"
            "loop for path following and teleop drive. Use VelocityVoltage\n"
            "control requests in Phoenix 6.\n\n"
            "Phoenix 6 units: velocity is in rotations per second (rps)\n"
            "at the motor shaft. If you think in m/s at the wheel,\n"
            "convert: rps = (m/s) / (wheel circumference) * gear ratio.\n\n"

            "Step 1 — kV (velocity feed-forward)\n"
            "------------------------------------\n"
            "   - Set ALL gains to 0.\n"
            "   - Drive the robot in a straight line at a constant\n"
            "     speed using open-loop voltage.\n"
            "   - Record the voltage and the measured motor velocity.\n"
            "   - kV = applied voltage / measured velocity (rps).\n"
            "   - This should get the drivetrain to ~90% of target.\n"
            "   - Tip: use SysId (WPILib System Identification) for\n"
            "     a more precise kV characterization if available.\n\n"

            "Step 2 — kS (static friction)\n"
            "------------------------------\n"
            "   - kS is the voltage to overcome static friction and\n"
            "     start the wheels turning from a standstill.\n"
            "   - Place the robot on the ground (not on blocks) and\n"
            "     slowly increase voltage until wheels start moving.\n"
            "   - Carpet vs. hard floor will give different values;\n"
            "     tune on the surface you'll compete on.\n"
            "   - Typical values: 0.1 - 0.4V depending on drivetrain.\n\n"

            "Step 3 — kP (proportional correction)\n"
            "--------------------------------------\n"
            "   - With kV and kS set, the wheels should be close to\n"
            "     the target speed but not perfectly tracking.\n"
            "   - Increase kP until the drivetrain responds quickly\n"
            "     to velocity changes (setpoint steps).\n"
            "   - Watch for oscillation in the graph — if the actual\n"
            "     velocity bounces around the setpoint, kP is too high.\n"
            "   - For drivetrains, a slightly underdamped response\n"
            "     (small overshoot) is often acceptable for agility.\n\n"

            "Step 4 — kD (derivative damping) — optional\n"
            "--------------------------------------------\n"
            "   - Helps reduce overshoot during fast velocity changes\n"
            "     (e.g., sudden direction changes in teleop).\n"
            "   - Start at ~1/10th of kP and increase gradually.\n"
            "   - Too much kD makes the drivetrain feel sluggish\n"
            "     and amplifies encoder noise.\n\n"

            "Step 5 — kA (acceleration feed-forward) — optional\n"
            "---------------------------------------------------\n"
            "   - kA adds output proportional to the requested\n"
            "     acceleration, useful with Motion Magic profiles.\n"
            "   - For teleop velocity control, usually leave at 0.\n"
            "   - For autonomous path following with acceleration\n"
            "     constraints, kA helps track aggressive profiles.\n\n"

            "Step 6 — kI (integral) — generally avoid\n"
            "------------------------------------------\n"
            "   - Drivetrain velocity loops rarely need kI.\n"
            "   - If there is persistent steady-state error, it usually\n"
            "     means kV is inaccurate — re-measure it first.\n"
            "   - If you must use kI, keep it extremely small and set\n"
            "     an IZone to prevent integral windup.\n\n"

            "Troubleshooting\n"
            "---------------\n"
            "   - Robot curves when driving straight: one side has\n"
            "     different friction — tune kS per side if needed.\n"
            "   - Sluggish response: increase kP or verify kV.\n"
            "   - Oscillation at constant speed: reduce kP.\n"
            "   - Jerky during acceleration: add small kD or kA.\n"
            "   - Path following drift: verify kV with SysId."
        ),
    ),
    "Elevator": SubsystemConfig(
        name="Elevator",
        nt_prefix="/PIDTuner/Elevator/",
        defaults=GainDefaults(kP=0.05, kI=0.0, kD=0.005, kS=0.0, kV=0.0, kA=0.0, kG=0.0),
        graph_label="Position (rotations)",
        gain_ranges={
            "kP": (0.0, 0.5, 0.005),
            "kI": (0.0, 0.01, 0.0001),
            "kD": (0.0, 0.5, 0.005),
            "kS": (0.0, 0.5, 0.005),
            "kV": (0.0, 0.1, 0.001),
            "kA": (0.0, 0.1, 0.001),
            "kG": (0.0, 1.0, 0.01),
        },
        tuning_tips=(
            "Elevator Tuning Guide (Position Control — Phoenix 6)\n"
            "=====================================================\n\n"
            "Overview: Elevators use position closed-loop control to\n"
            "move to and hold at specific heights. Use PositionVoltage\n"
            "or MotionMagicVoltage control requests in Phoenix 6.\n\n"
            "Phoenix 6 units: position is in rotations at the motor\n"
            "shaft. Convert to real-world height using your gear ratio\n"
            "and spool diameter: height = rotations * spool_circumference\n"
            "/ gear_ratio.\n\n"
            "IMPORTANT: In your Phoenix 6 Slot config, set:\n"
            "   slot.GravityType = GravityTypeValue.Elevator_Static\n"
            "This tells Phoenix 6 to apply kG as a constant offset\n"
            "(appropriate for elevators, unlike arms which need cosine).\n\n"

            "Step 1 — kG (gravity compensation)\n"
            "------------------------------------\n"
            "   - Set ALL gains to 0.\n"
            "   - Manually hold the elevator at mid-height and note\n"
            "     the position (or disable the motor and let it fall).\n"
            "   - Slowly increase kG until the elevator holds its\n"
            "     position without drifting up or down.\n"
            "   - kG is the constant voltage that fights gravity.\n"
            "   - Getting kG right is critical — without it, kP has to\n"
            "     fight both error AND gravity, leading to poor tuning.\n"
            "   - Typical values: 0.2 - 0.6V depending on elevator\n"
            "     weight, gearing, and motor count.\n\n"

            "Step 2 — kP (proportional positioning)\n"
            "---------------------------------------\n"
            "   - With kG holding the elevator steady, set a position\n"
            "     setpoint a few inches above current position.\n"
            "   - Increase kP until the elevator moves to the setpoint.\n"
            "   - Watch the graph: the elevator should reach the target\n"
            "     without excessive oscillation.\n"
            "   - If it oscillates around the target, reduce kP by\n"
            "     ~20-30% until it settles cleanly.\n"
            "   - kP units: volts per rotation of position error.\n\n"

            "Step 3 — kD (derivative damping) — important!\n"
            "----------------------------------------------\n"
            "   - For position control, kD is essential — don't skip it.\n"
            "   - kD opposes the velocity of the elevator, acting as\n"
            "     a brake that prevents overshoot.\n"
            "   - Start at ~1/10th of kP and increase until overshoot\n"
            "     is eliminated.\n"
            "   - Too much kD makes the elevator move very slowly\n"
            "     and may vibrate near the target.\n"
            "   - A well-tuned kD lets you use a higher kP for faster\n"
            "     response without oscillation.\n\n"

            "Step 4 — kS (static friction) — optional\n"
            "------------------------------------------\n"
            "   - kS compensates for mechanical friction in the\n"
            "     elevator (bearings, chain/belt, slides).\n"
            "   - If the elevator sticks or stutters at low speeds,\n"
            "     add kS to help it break free.\n"
            "   - Find it by slowly increasing open-loop voltage\n"
            "     until the elevator just starts to move.\n\n"

            "Step 5 — kV (velocity feed-forward) — for Motion Magic\n"
            "-------------------------------------------------------\n"
            "   - Only needed if using MotionMagicVoltage requests.\n"
            "   - kV adds voltage proportional to the cruise velocity\n"
            "     in the motion profile.\n"
            "   - For basic PositionVoltage, leave at 0.\n\n"

            "Step 6 — kI (integral) — use with caution\n"
            "-------------------------------------------\n"
            "   - If there is persistent steady-state error (the\n"
            "     elevator sits 1-2mm away from target), add kI.\n"
            "   - First check: is kG accurate? A wrong kG often\n"
            "     looks like steady-state error.\n"
            "   - If you must use kI, keep it very small and set\n"
            "     an IZone in Phoenix 6 to limit the error range\n"
            "     where integration is active (e.g., only within\n"
            "     0.5 rotations of the target).\n"
            "   - kI windup on elevators is dangerous — it can cause\n"
            "     the elevator to slam into hard stops.\n\n"

            "Step 7 — kA (acceleration feed-forward) — advanced\n"
            "---------------------------------------------------\n"
            "   - Only useful with Motion Magic profiles.\n"
            "   - kA helps the elevator accelerate faster by\n"
            "     anticipating the torque needed.\n"
            "   - For basic position control, leave at 0.\n\n"

            "Troubleshooting\n"
            "---------------\n"
            "   - Elevator drifts down slowly: increase kG.\n"
            "   - Elevator creeps up slowly: decrease kG.\n"
            "   - Oscillates around setpoint: reduce kP, add kD.\n"
            "   - Overshoots then settles: increase kD.\n"
            "   - Sluggish movement: increase kP (and verify kG).\n"
            "   - Sticks/stutters at low speed: add kS.\n"
            "   - Slams into top/bottom: add software limits in\n"
            "     Phoenix 6 (SoftwareLimitSwitchConfigs) and check\n"
            "     for kI windup."
        ),
    ),
}

GAIN_KEYS = ["kP", "kI", "kD", "kS", "kV", "kA", "kG"]
