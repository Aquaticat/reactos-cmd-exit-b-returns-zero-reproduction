#!/usr/bin/env python3
"""Poll C:\\RCRESULT.TXT on a running raw ReactOS disk for the completion marker."""

from pathlib import Path
import re
import subprocess
import sys
import time


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: poll_results.py <install-disk.raw> <qemu-pid> <timeout-seconds>")
    disk = Path(sys.argv[1]).resolve()
    qemu_pid = int(sys.argv[2])
    timeout = float(sys.argv[3])
    with disk.open("rb") as handle:
        mbr = handle.read(512)
    partition_offset = None
    for index in range(4):
        entry = 446 + index * 16
        partition_type = mbr[entry + 4]
        start_lba = int.from_bytes(mbr[entry + 8 : entry + 12], "little")
        sectors = int.from_bytes(mbr[entry + 12 : entry + 16], "little")
        if partition_type != 0 and start_lba > 0 and sectors > 0:
            partition_offset = start_lba * 512
            break
    if partition_offset is None:
        raise SystemExit("installed disk has no partition in its MBR")
    target = f"{disk}@@{partition_offset}"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            subprocess.run(["kill", "-0", str(qemu_pid)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.CalledProcessError:
            print("QEMU exited before writing the completion marker")
            raise SystemExit(1)
        result = subprocess.run(
            ["mtype", "-i", target, "::/RCRESULT.TXT"],
            capture_output=True,
            check=False,
        )
        if re.search(rb"done-marker-[A-Za-z0-9]", result.stdout):
            print("completion marker found in C:\\RCRESULT.TXT")
            return
        time.sleep(2)
    print("timed out waiting for C:\\RCRESULT.TXT completion marker")
    raise SystemExit(1)


if __name__ == "__main__":
    main()
