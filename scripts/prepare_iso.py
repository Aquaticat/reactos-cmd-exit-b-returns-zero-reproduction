#!/usr/bin/env python3
"""Patch a ReactOS nightly boot ISO for unattended setup and a first-logon command file."""

from pathlib import Path
import subprocess
import sys

# The setup boot menu: no debugger wait on a machine that has no serial port,
# and the setup command's own options instead of txtsetup.sif's debug options.
FREELOADER_INI = "\r\n".join(
    [
        "[FREELOADER]",
        "DefaultOS=Setup",
        "TimeOut=0",
        "",
        "[Display]",
        "TitleText=ReactOS",
        "MinimalUI=Yes",
        "",
        "[Operating Systems]",
        'Setup="Setup"',
        "",
        "[Setup]",
        "BootType=ReactOSSetup",
        "Options=/SIFOPTIONSOVERRIDE /NODEBUG /FASTDETECT /NOGUIBOOT",
        "",
    ]
)

# Setup's answers: install to the first disk with no key pressed and run
# MVMSETUP.CMD from whichever CD drive has it at first logon.
UNATTEND_INF = "\r\n".join(
    [
        "[Unattend]",
        'Signature = "$ReactOS$"',
        "UnattendSetupEnabled = yes",
        "DestinationDiskNumber = 0",
        "DestinationPartitionNumber = 1",
        "InstallationDirectory=ReactOS",
        "BootLoaderLocation=2",
        'FullName="repro"',
        'ComputerName="ROSTEST"',
        'AdminPassword="repro"',
        "TimeZoneIndex=85",
        "DisableAutoDaylightTimeSet = 1",
        "FormatPartition=1",
        "AutoPartition = 1",
        "FsType = 0",
        "RappsDownload = no",
        "LocaleID = 409",
        "InstallationType = 0",
        "",
        "[GuiRunOnce]",
        r"%SystemRoot%\system32\cmd.exe /c for %d in (D E F G H) do if exist %d:\MVMSETUP.CMD %d:\MVMSETUP.CMD",
        "",
        "[Shell]",
        "DefaultThemesOff = yes",
        "",
    ]
)

UNATTEND_PATHS = {"amd64": "amd64/unattend.inf", "i386": "i386/unattend.inf"}


def extract(archive: Path, destination: Path, members: list[str] | None = None) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    command = ["7z", "x", "-y", f"-o{destination}", str(archive)]
    if members:
        command.extend(members)
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)


def only_offset(iso: bytes, original: bytes, name: str) -> int:
    first = iso.find(original)
    if first == -1:
        raise SystemExit(f"{name} was not found in the ISO")
    if iso.find(original, first + 1) != -1:
        raise SystemExit(f"{name} occurs more than once in the ISO")
    return first


def padded_bytes(text: str, length: int, name: str) -> bytes:
    body = text.encode("ascii")
    if len(body) > length:
        raise SystemExit(f"replacement for {name} is {len(body)} bytes, longer than the {length} bytes the ISO holds")
    padding = b"\r\n" * ((length - len(body) + 1) // 2)
    return body + padding[: length - len(body)]


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: prepare_iso.py <reactos-archive> <work-directory> <amd64|i386>")
    archive = Path(sys.argv[1]).resolve()
    work = Path(sys.argv[2]).resolve()
    arch = sys.argv[3]
    if arch not in UNATTEND_PATHS:
        raise SystemExit(f"unsupported architecture: {arch}")
    replacements = {"freeldr.ini": FREELOADER_INI, UNATTEND_PATHS[arch]: UNATTEND_INF}
    work.mkdir(parents=True, exist_ok=True)

    unpacked = work / "bootcd-unpacked"
    extract(archive, unpacked)
    iso_path = next(unpacked.glob("*.iso"))

    originals = work / "bootcd-originals"
    extract(iso_path, originals, list(replacements))

    iso_bytes = iso_path.read_bytes()
    with iso_path.open("r+b") as handle:
        for name, text in replacements.items():
            original = (originals / name).read_bytes()
            replacement = padded_bytes(text, len(original), name)
            handle.seek(only_offset(iso_bytes, original, name))
            handle.write(replacement)

        debug_options = "/DEBUG /DEBUGPORT=COM1 /BAUDRATE=115200 /SOS".encode("utf-16le")
        quiet_options = "/NODEBUG".ljust(len(debug_options) // 2).encode("utf-16le")
        position = 0
        patched = 0
        while True:
            found = iso_bytes.find(debug_options, position)
            if found == -1:
                break
            handle.seek(found)
            handle.write(quiet_options)
            patched += 1
            position = found + len(debug_options)
        if patched == 0:
            raise SystemExit("setup debug options string was not found in the ISO")

    final_iso = work / "boot.iso"
    iso_path.rename(final_iso)
    print(f"patched ISO written to {final_iso}")


if __name__ == "__main__":
    main()
