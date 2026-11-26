"""Stands in for PresentMon.exe in tests: writes CSV like it, then exits or hangs.

Usage: python fake_presentmon.py <mode> [counter_file]
  rows    header + 3 lines (one with NA), then exit 0
  hang    header + 1 line, then sleep until killed
  denied  "access denied" on stderr, exit 5 (like PresentMon without admin)
  noise   a garbage first line, then header + 1 line, exit 0
  cleanup only records the start in counter_file (stands in for the ETW cleanup call)
If counter_file is given, the script appends one line to it per start.
"""

import sys
import time

HEADER = "Application,ProcessID,SwapChainAddress,CPUStartTime,MsBetweenPresents,MsGPUBusy"


def out(line: str) -> None:
    print(line, flush=True)


mode = sys.argv[1]
if len(sys.argv) > 2:
    with open(sys.argv[2], "a", encoding="utf-8") as counter:
        counter.write("start\n")

if mode == "cleanup":
    sys.exit(0)
if mode == "denied":
    print("error: failed to start trace session: access denied.", file=sys.stderr, flush=True)
    sys.exit(5)
if mode == "noise":
    out("warning: something unexpected")
out(HEADER)
out("Game.exe,4242,0x1,1.000,16.6667,15.0")
if mode == "rows":
    out("Game.exe,4242,0x1,1.017,NA,NA")
    out("Game.exe,4242,0x1,1.033,16.6667,NA")
if mode == "hang":
    time.sleep(3600)
