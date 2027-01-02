"""Plays the computer inside the AWOS's network, to try SIMOLA's side where that computer can't reach it (staging).

It asks SIMOLA for the list, makes up a round a minute and hands it in with the program's own message. Nothing is pinged:
the answers are made up, and so are the faults.

    SIMOLA_AWOS_KEY=... python3 tools/awos_network_standin.py http://<web container>:8080 [--history 30] [--minutes 60]
                        [--silent "<device>" ...] [--all-silent]

``--silent`` names devices that don't answer, in the last ten minutes of the history and from then on; what stands behind
them in the topology is played as silent too when it is named as well. Never point it at production.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
import urllib.request
from typing import Any

BATCH = 60


def main() -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument("url")
    p.add_argument("--system", default="WIDN-CAT3")
    p.add_argument("--history", type=int, default=0, help="minutes before now to fill in first")
    p.add_argument("--minutes", type=int, default=0, help="how long to go on, a round a minute")
    p.add_argument("--silent", action="append", default=[], metavar="NAME")
    p.add_argument("--all-silent", action="store_true")
    a = p.parse_args()
    key = os.environ.get("SIMOLA_AWOS_KEY", "")
    if "simola.stamet" in a.url or not key:
        sys.exit("never for production, and it needs SIMOLA_AWOS_KEY")

    def send(rounds: list[dict[str, Any]]) -> dict[str, Any]:
        body = {"version": "stand-in", "sent": int(time.time() * 1000), "rounds": rounds}
        request = urllib.request.Request(
            f"{a.url.rstrip('/')}/api/v1/systems/{a.system}/awos-network",
            json.dumps(body).encode(),
            {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=20) as r:
            answer: dict[str, Any] = json.load(r)
            return answer

    devices = send([])["devices"]
    print(f"{len(devices)} devices:", ", ".join(d["name"] for d in devices))
    unknown = set(a.silent) - {d["name"] for d in devices}
    if unknown:
        sys.exit(f"not in the list: {', '.join(sorted(unknown))}")

    def played(ago: int) -> dict[str, Any]:
        def result(d: dict[str, Any]) -> dict[str, Any]:
            if ago < 10 and (a.all_silent or d["name"] in a.silent):
                return {"id": d["id"], "up": False}
            return {"id": d["id"], "up": True, "ms": random.choice((0, 1, 1, 1, 2, 3))}

        return {"at": int(time.time() * 1000) - ago * 60_000, "results": [result(d) for d in devices]}

    history = [played(ago) for ago in range(a.history, 0, -1)]
    for i in range(0, len(history), BATCH):
        send(history[i : i + BATCH])
    send([played(0)])
    print(f"{len(history) + 1} rounds handed in")
    for _ in range(a.minutes):
        time.sleep(60)
        send([played(0)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
