#!/bin/sh
# Pre-deploy guard: run on the Docker host before every Coolify deploy, start or restart of SIMOLA.
# Coolify creates each application's network WITHOUT a subnet, so the Docker daemon picks the range.
# This refuses (exit 1) unless no new network can land in a private range that may be routed on the
# intranet or LAN (172.16.0.0/12, 192.168.0.0/16): Docker's built-in pools are exactly those ranges.
#
# Ranges that must never appear on the host at all (for example the site intranet) are passed in
# SIMOLA_FORBIDDEN_NETS (comma-separated CIDRs). They are site-specific, so they are not stored here.
#   SIMOLA_FORBIDDEN_NETS=<cidr>[,<cidr>...] deploy/check-network-safety.sh
# Read-only: it creates, changes and restarts nothing.
set -eu

python3 - <<'EOF'
import ipaddress, json, os, subprocess, sys

PRIVATE = [ipaddress.ip_network("172.16.0.0/12"), ipaddress.ip_network("192.168.0.0/16")]
never = [ipaddress.ip_network(n.strip()) for n in os.environ.get("SIMOLA_FORBIDDEN_NETS", "").split(",") if n.strip()]
problems = []

# 1. Ranges that must never be used may not appear in any route or address on the host.
routes = subprocess.run(["ip", "-4", "route"], capture_output=True, text=True).stdout
addrs = subprocess.run(["ip", "-4", "-br", "addr"], capture_output=True, text=True).stdout
for line in (routes + addrs).splitlines():
    for tok in line.replace("/", " /").split():
        try:
            ip = ipaddress.ip_address(tok)
        except ValueError:
            continue
        for net in never:
            if ip in net:
                problems.append(f"forbidden range {net} in use on the host: {line.strip()}")

# 2. The daemon must have address pools, none overlapping a private or forbidden range.
path = "/etc/docker/daemon.json"
try:
    cfg = json.load(open(path))
except FileNotFoundError:
    cfg = {}
pools = cfg.get("default-address-pools") or []
if not pools:
    problems.append(f"{path} has no default-address-pools: Docker would use its built-in 172.17-31.x/16 pool")
for p in pools:
    base = ipaddress.ip_network(p["base"])
    for bad in PRIVATE + never:
        if base.overlaps(bad):
            problems.append(f"address pool {base} overlaps {bad}")

# 3. The pools must be in effect: the running daemon itself says which ones it hands out. It may have been started before
# daemon.json last changed: a reload takes over some settings, but not the pools.
def spans(found):
    return sorted((str(ipaddress.ip_network(p.get("base") or p["Base"])), int(p.get("size") or p["Size"])) for p in found)

info = subprocess.run(["docker", "info", "--format", "{{json .DefaultAddressPools}}"], capture_output=True, text=True)
try:
    running = json.loads(info.stdout) or []
except json.JSONDecodeError:
    running = None
if info.returncode or running is None:
    problems.append("the running Docker does not say which address pools it uses")
elif pools and spans(running) != spans(pools):
    problems.append(f"the running Docker uses {spans(running) or 'its built-in pools'}, {path} says {spans(pools)}: restart Docker")
for p in running or []:
    base = ipaddress.ip_network(p["Base"])
    for bad in PRIVATE + never:
        if base.overlaps(bad):
            problems.append(f"the running Docker hands out {base}, which overlaps {bad}")

if problems:
    print("NETWORK SAFETY CHECK FAILED - do not deploy:")
    for p in problems:
        print("  -", p)
    sys.exit(1)
checked = f"; forbidden ranges absent: {', '.join(map(str, never))}" if never else ""
print("network safety check passed: new Docker networks come from", ", ".join(p["base"] for p in pools) + checked)
EOF
