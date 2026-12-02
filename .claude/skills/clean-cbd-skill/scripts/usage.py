#!/usr/bin/env python3
"""Plan-usage guard for parallel cleaning runs (stdlib only, runs with python3).

The model cannot see how much of the Claude session limit (5-hour window) is
used; only the status line receives it. So the status line runs

    python3 …/usage.py statusline        # stdin: Claude Code status JSON

which saves `rate_limits` to ~/.cache/claude-usage/latest.json (plus a history
for the burn rate) and prints a short status line. Before each batch of
subagents the orchestrator runs

    python3 .claude/skills/clean-cbd-skill/scripts/usage.py check [--max 4]

which prints the usage, the burn rate, and the last line `AGENTS=N`: how many
subagents may be launched now (0 = launch none, let the running ones finish).
Exit code 0 when N > 0, 1 when N == 0, 2 when no fresh usage data exists.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

DIR = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "claude-usage"
LATEST = DIR / "latest.json"
HISTORY = DIR / "history.jsonl"
STALE = 15 * 60          # seconds after which the saved numbers are not trusted
RATE_WINDOW = 30 * 60    # burn rate over the last 30 minutes
# (5-hour usage below, max agents as a share of --max)
STEPS = [(50, 1.0), (65, 0.5), (75, 0.25), (85, 0.0)]
STOP_AT = 85             # at or above this: no new agents
# a batch of agents needs about this many minutes; don't start one that the
# projected burn would not let finish
BATCH_MIN = 20


def cmd_statusline() -> int:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        data = {}
    rl = data.get("rate_limits") or {}
    parts = []
    model = (data.get("model") or {}).get("display_name")
    if model:
        parts.append(model)
    ctx = (data.get("context_window") or {}).get("used_percentage")
    if ctx is not None:
        parts.append(f"ctx {ctx:.0f}%")
    if rl:
        rec = {"t": int(time.time())}
        for key, label in (("five_hour", "5h"), ("seven_day", "7d")):
            w = rl.get(key)
            if w and w.get("used_percentage") is not None:
                rec[key] = {"used": w["used_percentage"], "resets_at": w.get("resets_at")}
                reset = (time.strftime(" →%H:%M", time.localtime(w["resets_at"]))
                         if key == "five_hour" and w.get("resets_at") else "")
                parts.append(f"{label} {w['used_percentage']:.0f}%{reset}")
        try:
            DIR.mkdir(parents=True, exist_ok=True)
            tmp = LATEST.with_suffix(".tmp")
            tmp.write_text(json.dumps(rec), encoding="utf-8")
            tmp.replace(LATEST)
            with HISTORY.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
            # keep the history short
            lines = HISTORY.read_text(encoding="utf-8").splitlines()
            if len(lines) > 2000:
                HISTORY.write_text("\n".join(lines[-1000:]) + "\n", encoding="utf-8")
        except OSError:
            pass
    print(" · ".join(parts))
    return 0


def burn_rate(now: float, used: float, resets_at: int | None) -> float | None:
    """Percentage points per minute over the last RATE_WINDOW, same 5h window."""
    if not HISTORY.exists():
        return None
    old = None
    for line in HISTORY.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        w = rec.get("five_hour")
        if not w or w.get("resets_at") != resets_at or now - rec["t"] > RATE_WINDOW:
            continue
        old = (rec["t"], w["used"])
        break  # oldest record inside the window
    if not old or now - old[0] < 120:
        return None
    return max(0.0, (used - old[1]) / ((now - old[0]) / 60))


def cmd_check(max_agents: int) -> int:
    now = time.time()
    if not LATEST.exists():
        print("NO DATA: the status line has not saved any usage yet (is it set to "
              "usage.py statusline? Pro/Max plan? first answer of the session given?)")
        print("AGENTS=1")
        return 2
    rec = json.loads(LATEST.read_text(encoding="utf-8"))
    age = now - rec["t"]
    w = rec.get("five_hour")
    if not w:
        print("NO DATA: no 5-hour window in the saved usage")
        print("AGENTS=1")
        return 2
    used, resets_at = w["used"], w.get("resets_at")
    left_min = (resets_at - now) / 60 if resets_at else None
    if resets_at and now >= resets_at:
        print(f"5h window reset at {time.strftime('%H:%M', time.localtime(resets_at))}; "
              f"no fresh numbers yet")
        print(f"AGENTS={max_agents}")
        return 0
    week = rec.get("seven_day", {}).get("used")
    rate = burn_rate(now, used, resets_at)

    share = next((s for limit, s in STEPS if used < limit), 0.0)
    n = int(max_agents * share + 0.5) if share else 0
    if used < STOP_AT and n == 0:
        n = 1
    why = f"5h at {used:.0f}%"
    if rate is not None and rate > 0:
        to_stop = (STOP_AT - used) / rate  # minutes until STOP_AT at this rate
        if to_stop < BATCH_MIN and (left_min is None or to_stop < left_min):
            n = 0
            why += f", {STOP_AT}% reached in ~{to_stop:.0f} min at the current rate"
    if week is not None and week >= 95:
        n = 0
        why += f", weekly limit at {week:.0f}%"
    if age > STALE:
        n = min(n, 1)
        why += f", data {age / 60:.0f} min old"

    print(f"5h: {used:.0f}% used"
          + (f", resets {time.strftime('%H:%M', time.localtime(resets_at))} "
             f"(in {left_min:.0f} min)" if left_min is not None else "")
          + (f" · 7d: {week:.0f}%" if week is not None else "")
          + (f" · burn {rate:.2f} %/min" if rate is not None else " · burn n/a")
          + f" · data {age / 60:.0f} min old")
    print(f"reason: {why}")
    print(f"AGENTS={n}")
    return 0 if n else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("statusline")
    p = sub.add_parser("check")
    p.add_argument("--max", type=int, default=4, help="agents allowed with plenty left")
    args = ap.parse_args()
    return cmd_statusline() if args.cmd == "statusline" else cmd_check(args.max)


if __name__ == "__main__":
    sys.exit(main())
