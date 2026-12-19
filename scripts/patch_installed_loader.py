#!/usr/bin/env python3
"""Replace C:\\freeldr.ini on a raw ReactOS install disk with a /NODEBUG boot menu."""

from pathlib import Path
import subprocess
import sys

MENU = "\r\n".join(
    [
        "[FREELOADER]",
        "DefaultOS=ReactOS",
        "TimeOut=0",
        "",
        "[Display]",
        "TitleText=ReactOS",
        "MinimalUI=Yes",
        "",
        "[Operating Systems]",
        'ReactOS="ReactOS"',
        "",
        "[ReactOS]",
        "BootType=Windows2003",
        r"SystemPath=multi(0)disk(0)rdisk(0)partition(1)\ReactOS",
        "Options=/FASTDETECT /NODEBUG",
        "",
    ]
).encode("ascii")


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: patch_installed_loader.py <install-disk.raw> <case-files-dir>")
    disk = Path(sys.argv[1]).resolve()
    case_files = Path(sys.argv[2]).resolve()
    with disk.open("rb") as handle:
        mbr = handle.read(512)
    if len(mbr) != 512 or mbr[510:512] != b"\x55\xaa":
        raise SystemExit("installed disk has no MBR signature")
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

    menu_path = disk.with_suffix(".freeldr.ini")
    menu_path.write_bytes(MENU)
    target = f"{disk}@@{partition_offset}"
    subprocess.run(["mattrib", "-i", target, "-r", "-h", "-s", "::/FREELDR.INI"], check=False)
    subprocess.run(["mcopy", "-o", "-i", target, str(menu_path), "::/FREELDR.INI"], check=True)
    check = subprocess.run(
        ["mtype", "-i", target, "::/FREELDR.INI"],
        capture_output=True,
        text=True,
        check=True,
    )
    if "/NODEBUG" not in check.stdout:
        raise SystemExit("mtype did not read back the /NODEBUG menu")
    for source in sorted(case_files.glob("*.CMD")):
        subprocess.run(["mcopy", "-o", "-i", target, str(source), f"::/{source.name}"], check=True)
    print("patched C:\\freeldr.ini with /NODEBUG and copied test files")


if __name__ == "__main__":
    main()
