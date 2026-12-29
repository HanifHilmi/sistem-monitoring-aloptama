"""The talk between the worker and the drawing service: a line of JSON, then as many bytes as it says.

They share a socket file and nothing else, so the drawing service needs no network (D:PIC-S8).
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

MAX_HEAD = 16 * 1024
MAX_BODY = 8 * 1024 * 1024


class WireError(Exception):
    """The other side sent something that isn't a message, or too much."""


async def send(writer: asyncio.StreamWriter, head: dict[str, Any], body: bytes = b"") -> None:
    # one write, so messages of tasks that answer at the same time never mix
    writer.write(json.dumps({**head, "size": len(body)}).encode() + b"\n" + body)
    await writer.drain()


async def receive(reader: asyncio.StreamReader) -> tuple[dict[str, Any], bytes] | None:
    """The next message; None once the other side has closed."""
    try:
        line = await reader.readline()
    except ValueError as exc:  # longer than the reader's limit
        raise WireError("message too long") from exc
    if not line:
        return None
    if len(line) > MAX_HEAD:
        raise WireError("message too long")
    try:
        head = json.loads(line)
        size = int(head["size"])
    except (ValueError, KeyError, TypeError) as exc:
        raise WireError("not a message") from exc
    if not 0 <= size <= MAX_BODY:
        raise WireError("body too large")
    try:
        return head, await reader.readexactly(size)
    except asyncio.IncompleteReadError:
        return None
