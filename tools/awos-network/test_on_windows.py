"""Runs the real awos-network.ps1 on Windows against a stand-in for SIMOLA (CI job "awos-network", about 5 minutes).

It installs the program as an administrator would, lets Windows run it as Local Service, and checks what reaches the
stand-in: who answered, what is refused, what follows after an interruption, and that removing it leaves nothing. It adds
a small network of its own to the machine, so run it on a throwaway Windows only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "awos-network.ps1"
DATA = Path(os.environ.get("ProgramData", "")) / "SIMOLA AWOS network"
FILES = Path(os.environ.get("ProgramFiles", "")) / "SIMOLA AWOS network"
TASK = "SIMOLA AWOS network"
KEY = "simola_" + "k" * 43
AHEAD_S = 3637  # the stand-in's clock is an hour and some seconds ahead of this machine's
NETWORK = "10.77.77"
DEVICES = [
    {"id": 1, "name": "This machine", "addresses": [f"{NETWORK}.1"]},
    {"id": 2, "name": "Nobody", "addresses": [f"{NETWORK}.50"]},
    {"id": 3, "name": "Outside", "addresses": ["198.51.100.7"]},
    {"id": 4, "name": "Two | addresses", "addresses": ["198.51.100.8", f"{NETWORK}.1"]},
]

answer_with = 200
messages: list[dict[str, Any]] = []  # {got: the stand-in's time in ms, body, agent}
failed: list[str] = []


class StandIn(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        now = int((time.time() + AHEAD_S) * 1000)
        status = 401 if self.headers["Authorization"] != f"Bearer {KEY}" else answer_with
        if self.path != "/api/v1/systems/WIDN-CAT3/awos-network":
            status = 404
        if status == 200:
            messages.append({"got": now, "body": body, "agent": self.headers["User-Agent"]})
        out = json.dumps({"now": now, "devices": DEVICES} if status == 200 else {"code": "x"}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *_: object) -> None:
        pass


def check(ok: bool, what: str) -> None:
    print(("ok    " if ok else "WRONG ") + what, flush=True)
    if not ok:
        failed.append(what)
        show(what)


def show(what: str) -> None:
    """An error on the run's page, where it can be read without the whole log."""
    print(
        "::error title=awos-network.ps1::" + what.replace("%", "%25").replace("\r", "").replace("\n", "%0A"),
        flush=True,
    )


def powershell(*args: str, key: str = KEY, file: bool = True) -> tuple[int, str]:
    what = ["-File", str(PROGRAM), *args] if file else ["-Command", *args]
    shell = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", *what]
    r = subprocess.run(
        shell,
        capture_output=True,
        text=True,
        timeout=240,
        env=os.environ | {"SIMOLA_AWOS_KEY": key},
        check=False,
    )
    return r.returncode, (r.stdout + r.stderr).strip()


def rounds() -> list[dict[str, Any]]:
    """Every round that arrived: its time by the stand-in's clock, and the results by device."""
    return [
        {"time": m["got"] - (m["body"]["sent"] - r["at"]), "results": {x["id"]: x for x in r["results"]}}
        for m in list(messages)
        for r in m["body"]["rounds"]
    ]


def wait_for(n: int, seconds: int = 90) -> bool:
    until = time.time() + seconds
    while len(rounds()) < n and time.time() < until:
        time.sleep(1)
    return len(rounds()) >= n


def main() -> int:
    global answer_with
    server = ThreadingHTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    install = ["-Install", "-Url", url, "-Network", f"{NETWORK}.0/24"]

    # a network of our own, on a virtual switch if there is one: nobody answers there but this machine
    _, card = powershell(
        "$c = @(Get-NetAdapter -IncludeHidden | Where-Object { $_.Status -eq 'Up' -and $_.Name -like 'vEthernet*' } | "
        "ForEach-Object Name) + 'Loopback Pseudo-Interface 1' | Select-Object -First 1; New-NetIPAddress "
        f"-InterfaceAlias $c -IPAddress {NETWORK}.1 -PrefixLength 24 | Out-Null; $c",
        file=False,
    )
    print(f"network {NETWORK}.0/24 on {card!r}", flush=True)
    time.sleep(5)  # Windows first makes sure that nobody else has the address

    for wrong in ("172.20.1.0/24", "8.8.8.0/24", f"{NETWORK}.0/16", "10.1.2.3"):
        code, said = powershell("-Install", "-Url", url, "-Network", wrong)
        check(code == 1 and not FILES.exists(), f"the network {wrong} is refused: {said}")
    code, said = powershell("-Install", "-Url", "http://example.com", "-Network", f"{NETWORK}.0/24")
    check(code == 1 and not FILES.exists(), f"an address without encryption is refused: {said}")
    code, said = powershell(*install, key="simola_" + "x" * 43)
    check(code == 1 and "401" in said and not DATA.exists(), f"a wrong key installs nothing: {said}")
    check(not messages, "nothing got in so far")

    code, said = powershell(*install)
    print(said, flush=True)
    check(code == 0 and "Answered" in said, "installed, and the first round was made")
    check(wait_for(1), "the first round arrived")
    log = DATA / "log.txt"
    if failed:
        show(said)
        show(log.read_text("utf-8") if log.exists() else "no log")
        show(powershell(f"Get-ScheduledTaskInfo '{TASK}' | Format-List", file=False)[1])
        return 1
    first = rounds()[0]
    check(set(first["results"]) == {1, 2, 4}, "a device outside the network is never in the results")
    check(first["results"][1]["up"] and "ms" in first["results"][1], "this machine answers, with a time")
    check(first["results"][4]["up"], "of two addresses the one inside is used")
    if card.startswith("vEthernet"):
        check(not first["results"][2]["up"], "an address that nobody has does not answer")
    check(
        5 <= first["time"] / 1000 % 60 <= 20,
        f"made early in SIMOLA's minute: {first['time'] / 1000 % 60:.1f}",
    )
    check(messages[0]["agent"].startswith("SIMOLA-AWOS-network/"), "it says what it is")
    _, who = powershell(f"(Get-ScheduledTask '{TASK}').Principal.UserId", file=False)
    check("LOCAL" in who.upper() and "SERVICE" in who.upper(), f"it runs as {who}")
    rights = subprocess.run(["icacls", str(DATA)], capture_output=True, text=True, check=True).stdout
    check("Users" not in rights and "Everyone" not in rights, "other accounts can't look into its folder")
    check(KEY not in log.read_text("utf-8"), "the key is not in its log")

    answer_with = 503
    have = len(rounds())
    until = time.time() + 100
    while not (DATA / "waiting.txt").exists() and time.time() < until:
        time.sleep(1)
    check((DATA / "waiting.txt").exists(), "a round that can't be sent waits in a file")
    # a restart in between, as after a power cut
    powershell(f"Stop-ScheduledTask '{TASK}'; Start-Sleep 2; Start-ScheduledTask '{TASK}'", file=False)
    time.sleep(8)
    check(len(rounds()) == have, "nothing arrived meanwhile")
    answer_with = 200
    check(wait_for(have + 2, 130), "the newest round and the one that waited arrive")
    minutes = sorted(int(r["time"] // 60000) for r in rounds())
    check(
        len(set(minutes)) == len(minutes),
        f"each round has a minute of its own: {[m - minutes[0] for m in minutes]}",
    )
    time.sleep(3)
    check(not (DATA / "waiting.txt").exists(), "nothing waits any more")
    code, said = powershell("-Status")
    print(said, flush=True)
    check("Problem:           none" in said, "its status says so")
    code, said = powershell("-Test")
    check(code == 0 and "Nothing was sent" in said, f"a round by hand: {said}")

    powershell(f"Remove-NetIPAddress -IPAddress {NETWORK}.1 -Confirm:$false", file=False)
    have = len(rounds())
    check(wait_for(have + 2, 150), "rounds go on without the network")
    check(
        not any(x["up"] for x in rounds()[-1]["results"].values()),
        "then nothing answers, and nothing is pinged",
    )

    code, said = powershell("-Remove")
    check(code == 0 and not DATA.exists() and not FILES.exists(), f"removed: {said}")
    _, left = powershell(f"@(Get-ScheduledTask '{TASK}' -ErrorAction SilentlyContinue).Count", file=False)
    check(left == "0", "its task is gone")
    print(f"{len(failed)} wrong", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
