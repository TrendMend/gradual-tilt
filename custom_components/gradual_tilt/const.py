"""Constants."""

DOMAIN = "gradual_tilt"

CONF_COVERS = "covers"
CONF_TARGET = "target_value"
CONF_TOLERANCE = "tolerance"
CONF_CALC = "calculate"
CONF_STEP = "step_size"
CONF_WAIT = "wait_seconds"
CONF_TOTAL = "total_minutes"
CONF_DELAY = "first_move_delay"
CONF_RETRIES = "retries"
CONF_IF_INVALID = "if_invalid"

# The optional schedules. Each has its own on/off, time and target.
SCHEDULES = ("open", "close")
SCHEDULE_DEFAULTS = {
    "open": {"enabled": False, "time": "07:00:00", "target": 50},
    "close": {"enabled": False, "time": "21:00:00", "target": 0},
}


def schedule_key(slot: str, what: str) -> str:
    return f"{slot}_{what}"


IF_INVALID_STOP = "stop"
IF_INVALID_ADJUST = "adjust"

STATUS_IDLE = "idle"
STATUS_RUNNING = "running"
STATUS_MISSED = "missed_target"
STATUSES = [STATUS_IDLE, STATUS_RUNNING, STATUS_MISSED]

# Time allowed for a cover to settle before its position is checked.
SETTLE_SECONDS = 30
# A run interrupted by a restart is dropped if it ended longer ago than this.
RESUME_GRACE_SECONDS = 3600
