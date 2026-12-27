"""Settings. The folders come from the environment, all else is here."""
import datetime as dt
import os
from pathlib import Path

STORE = Path(os.environ.get("STRONGROOM_STORE", "store"))
DATABASE = os.environ.get("STRONGROOM_DB", "strongroom.db")

VAULT, MIRROR = "vault", "mirror"
PLACES = (VAULT, MIRROR)
ALGORITHM = "sha256"

# The night, in UTC. It begins on one day and ends on the next.
NIGHT_BEGINS = dt.time(22, 0)
NIGHT_ENDS = dt.time(5, 0)
PAUSE = 0.05  # seconds after each file that a job reads

MIRROR_LOOKS_BACK_DAYS = 3
PURGE_AFTER_DAYS = 30
CHECK_EVERY_DAYS = {VAULT: 90, MIRROR: 180}

ARCHIVISTS = "archivists@wexholme.example"
