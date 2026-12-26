"""Parking fee rules. Amounts are in VND and come from environment variables."""
import math
import os

FIRST_BLOCK_HOURS = int(os.environ.get("FIRST_BLOCK_HOURS", "2"))
FIRST_BLOCK_FEE = int(os.environ.get("FIRST_BLOCK_FEE", "5000"))
HOURLY_FEE = int(os.environ.get("HOURLY_FEE", "2000"))
DAILY_CAP = int(os.environ.get("DAILY_CAP", "30000"))

DAY = 24 * 3600


def compute_fee(seconds):
    """First block is a flat fee, then each started hour is charged, capped per 24 hours."""
    if seconds < 0:
        raise ValueError("Exit time is earlier than entry time")

    days, rest = divmod(seconds, DAY)
    if days and not rest:
        return int(days * DAILY_CAP)

    extra_hours = max(0, math.ceil(rest / 3600) - FIRST_BLOCK_HOURS)
    last_day = min(DAILY_CAP, FIRST_BLOCK_FEE + extra_hours * HOURLY_FEE)
    return int(days * DAILY_CAP + last_day)
