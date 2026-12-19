#!/usr/bin/env python3
"""Take periodic QEMU monitor screendumps and convert them to PNG for diagnosis."""

from pathlib import Path
import os
import socket
import struct
import sys
import time
import zlib


def png_bytes(width: int, height: int, rgb: bytes) -> bytes:
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    rows = bytearray()
    stride = width * 3
    for y in range(height):
        rows.append(0)
        rows.extend(rgb[y * stride : (y + 1) * stride])
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b"")


def ppm_to_png(ppm_path: Path, png_path: Path) -> None:
    data = ppm_path.read_bytes()
    if not data.startswith(b"P6"):
        raise ValueError(f"{ppm_path} is not a binary PPM")
    fields: list[bytes] = []
    position = 2
    while len(fields) < 3:
        while data[position : position + 1].isspace():
            position += 1
        if data[position : position + 1] == b"#":
            while data[position : position + 1] not in (b"\n", b""):
                position += 1
            continue
        start = position
        while not data[position : position + 1].isspace():
            position += 1
        fields.append(data[start:position])
    position += 1
    width, height, maximum = (int(field) for field in fields)
    if maximum != 255:
        raise ValueError(f"only 8-bit PPM is supported, got {maximum}")
    png_path.write_bytes(png_bytes(width, height, data[position : position + width * height * 3]))


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: monitor_qemu.py <monitor.sock> <qemu-pid> <output-directory>")
    monitor_path = Path(sys.argv[1]).resolve()
    qemu_pid = int(sys.argv[2])
    out_dir = Path(sys.argv[3]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "monitor.log"

    deadline = time.monotonic() + 30
    while not monitor_path.exists():
        if time.monotonic() > deadline:
            log_path.write_text("monitor socket never appeared\n")
            return
        time.sleep(0.2)

    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.settimeout(2)
    connection.connect(str(monitor_path))
    log_lines: list[str] = []
    started = time.monotonic()
    capture = 0
    while time.monotonic() - started < 420:
        try:
            os.kill(qemu_pid, 0)
        except OSError:
            break
        elapsed = time.monotonic() - started
        if capture == 0 or elapsed >= capture * 15:
            ppm_path = out_dir / f"screen-{capture:03d}.ppm"
            png_path = out_dir / f"screen-{capture:03d}.png"
            command = f"screendump {ppm_path}\n".encode()
            try:
                connection.sendall(command)
                time.sleep(0.4)
                if ppm_path.exists():
                    ppm_to_png(ppm_path, png_path)
                    ppm_path.unlink()
                    log_lines.append(f"{elapsed:.1f}s captured {png_path.name}")
                else:
                    log_lines.append(f"{elapsed:.1f}s no screendump file")
            except OSError as error:
                log_lines.append(f"{elapsed:.1f}s monitor error {error}")
                break
            capture += 1
        time.sleep(0.5)
    log_path.write_text("\n".join(log_lines) + "\n")
    connection.close()


if __name__ == "__main__":
    main()
