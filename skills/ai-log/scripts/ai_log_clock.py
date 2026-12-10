#!/usr/bin/env python3
"""Print the machine clock for an AI-use log: local time, offset, and UTC.
A logging skill reads this at the start and again at the end of a session.
Line 1 is the local time (ISO 8601, seconds, numeric offset); line 2 is
offset=+HH:MM; line 3 is utc=<same instant in UTC>. No arguments, no network.
The offset is the machine's where this runs; in a cloud sandbox that is the
server's offset, not the person's. Created 2026-10-08."""

from datetime import datetime, timezone


def main():
    now = datetime.now().astimezone()
    local = now.isoformat(timespec="seconds")
    print(local)
    print("offset=" + local[-6:])
    print("utc=" + now.astimezone(timezone.utc).isoformat(timespec="seconds"))


if __name__ == "__main__":
    main()
