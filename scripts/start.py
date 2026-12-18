"""Run the local API and app. Neither component listens on a public interface."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])
os.environ["NEXT_TELEMETRY_DISABLED"] = "1"
commands = [
    [
        ".venv/bin/python",
        "-m",
        "uvicorn",
        "hunch.api:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8319",
    ],
    [
        "node_modules/.bin/next",
        *(["start"] if "--production" in sys.argv else ["dev", "--webpack"]),
        "-H",
        "127.0.0.1",
        "-p",
        "3210",
    ],
]
processes = []
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
try:
    for cmd in commands:
        processes.append(subprocess.Popen(cmd))
    while all(p.poll() is None for p in processes):
        time.sleep(0.4)
    sys.exit(1)
except KeyboardInterrupt:
    pass
finally:
    for p in processes:
        p.terminate()
    for p in processes:
        p.wait()
