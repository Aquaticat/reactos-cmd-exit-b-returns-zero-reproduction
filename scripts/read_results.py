#!/usr/bin/env python3
"""Copy C:\\RCRESULT.TXT from a raw ReactOS disk to a host file."""

from pathlib import Path
import subprocess
import sys


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: read_results.py <install-disk.raw> <output-file>")
    disk = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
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
    subprocess.run(["mcopy", "-i", target, "::/RCRESULT.TXT", str(output)], check=True)


if __name__ == "__main__":
    main()
