"""Runs steps on the work dir's tally: {"zone", "folder", "steps": [["start"], ["take", events], ["report", day], ["time"]]}. Prints what
each report gave, and the CPU seconds up to each "time"."""
import json
import os
import sys
import time

job = json.load(sys.stdin)
os.environ["TZ"] = job["zone"]
time.tzset()
sys.path.append(sys.argv[1])
from tally import Service  # noqa: E402

service, out, since = None, [], time.process_time()
for step in job["steps"]:
    if step[0] == "start":
        service = Service(job["folder"])
    elif step[0] == "take":
        service.take(step[1])
    elif step[0] == "report":
        out.append(service.report(step[1]))
    else:
        out.append(time.process_time() - since)
        since = time.process_time()
print("\n" + json.dumps(out))
