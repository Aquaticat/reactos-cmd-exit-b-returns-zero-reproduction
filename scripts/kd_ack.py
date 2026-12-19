#!/usr/bin/env python3
"""Answer ReactOS KD packets on a QEMU serial socket and log their text."""

import os
from pathlib import Path
import re
import socket
import struct
import sys
import time

PACKET_LEADER = b"0000"
CONTROL_LEADER = b"iiii"
TRAILING = 0xAA


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit("usage: kd_ack.py <serial.sock> <qemu-pid> <log-file>")
    sock_path = Path(sys.argv[1]).resolve()
    qemu_pid = int(sys.argv[2])
    log_path = Path(sys.argv[3]).resolve()

    deadline = time.monotonic() + 30
    while not sock_path.exists():
        if time.monotonic() > deadline:
            log_path.write_text("serial socket never appeared\n")
            return
        time.sleep(0.2)

    connection = None
    while connection is None:
        attempt = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        attempt.settimeout(1)
        try:
            attempt.connect(str(sock_path))
            connection = attempt
        except OSError:
            attempt.close()
            if time.monotonic() > deadline:
                log_path.write_text("could not connect to serial socket\n")
                return
            time.sleep(0.1)
    connection.setblocking(False)
    buffer = bytearray()
    log_lines: list[str] = []
    packets = 0
    remote_id = 0x80800000
    started = time.monotonic()
    while time.monotonic() - started < 900:
        try:
            os.kill(qemu_pid, 0)
        except OSError:
            break
        try:
            data = connection.recv(65536)
            if not data:
                break
            buffer.extend(data)
        except BlockingIOError:
            pass
        except OSError:
            break

        while True:
            leader_pos = -1
            for candidate in (PACKET_LEADER, CONTROL_LEADER):
                found = buffer.find(candidate)
                if found != -1 and (leader_pos == -1 or found < leader_pos):
                    leader_pos = found
            if leader_pos == -1:
                if len(buffer) > 4:
                    del buffer[:-4]
                break
            if len(buffer) < leader_pos + 16:
                break
            header = bytes(buffer[leader_pos : leader_pos + 16])
            leader, packet_type, byte_count, packet_id, checksum = struct.unpack("<IHHII", header)
            if leader == 0x69696969:
                del buffer[: leader_pos + 16]
                continue
            if len(buffer) < leader_pos + 16 + byte_count + 1:
                break
            payload = bytes(buffer[leader_pos + 16 : leader_pos + 16 + byte_count])
            trailing = buffer[leader_pos + 16 + byte_count]
            if trailing != TRAILING or (sum(payload) & 0xFFFFFFFF) != checksum:
                del buffer[: leader_pos + 1]
                continue
            del buffer[: leader_pos + 16 + byte_count + 1]
            ack = struct.pack("<IHHII", 0x69696969, 4, 0, packet_id & ~0x800, 0)
            try:
                connection.sendall(ack)
            except OSError:
                break
            packets += 1
            log_lines.append(f"[packet type={packet_type} bytes={byte_count} id={packet_id:#x}]\n")
            text = re.findall(rb"[ -~\r\n\t]{4,}", payload)
            for chunk in text:
                log_lines.append(chunk.decode("latin1"))
            if len(log_lines) > 4000:
                del log_lines[:2000]
            if packets % 50 == 0:
                log_path.write_text(
                    "".join(log_lines) + f"\n[packets acked: {packets}]\n"
                )
            if packet_type in (1, 7):
                state = bytearray(128)
                struct.pack_into("<I", state, 0, 0x3136)
                state_header = struct.pack("<IHHII", 0x30303030, 2, len(state), remote_id, sum(state) & 0xFFFFFFFF)
                try:
                    connection.sendall(state_header + bytes(state) + bytes([TRAILING]))
                except OSError:
                    break
                remote_id ^= 1
        time.sleep(0.001)
    log_path.write_text("".join(log_lines) + f"\n[packets acked: {packets}]\n")
    connection.close()


if __name__ == "__main__":
    main()
