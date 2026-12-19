# ReactOS cmd /c file.cmd exit /b 7 status reproduction

Reproduces one defect in ReactOS's `cmd.exe`:

`cmd.exe /d /c <file>` returns status 0 when the command file ends with
`exit /b 7`, where Windows returns 7.

This repository supports the upstream report titled
"cmd: `cmd /c file.cmd` returns 0 when the batch file ends with `exit /b 7`"
prepared for ReactOS Jira (project CORE, Shell component, cmd module).

## Pinned inputs

- ReactOS nightly `0.4.17-dev-1443-ga9f9b6b`, commit `a9f9b6b3564265852255ed984eca1db303a785bb`:
  <https://iso.reactos.org/bootcd/reactos-bootcd-0.4.17-dev-1443-ga9f9b6b-x64-msvc-win-dbg.7z>
  SHA-256 `40fb3edf4d69ee9723c1faab3bb288a98367a77f8a73076966a086646c0871c7`
- ReactOS `0.4.16-release` i386:
  <https://github.com/reactos/reactos/releases/download/0.4.16-release/ReactOS-0.4.16-i386.zip>
  SHA-256 `e5851510cf5b79ef51a76b8155dd5ef7faca1155f44d0a1d41c35b77ece4ce2a`

## What the workflow does

The GitHub Actions workflow `Reproduce cmd /c file.cmd exit /b 7 status` runs two
jobs on `ubuntu-26.04` with KVM access: the nightly x64 debug build and the
`0.4.16-release` i386 build. Each job:

1. Downloads its pinned archive and checks it by SHA-256.
2. Patches the boot ISO's `freeldr.ini` and `amd64/unattend.inf` or
   `i386/unattend.inf` in place, so setup installs unattended to the first IDE
   disk with no key pressed.
3. Builds a small test CD holding `MVMSETUP.CMD` and the command files under
   test, and a 16 MB FAT16 disk image holding a precreated `RCRESULT.TXT`.
4. Boots the patched ISO under QEMU with `-accel kvm`, installs ReactOS, and at
   first logon runs the command files through `cmd.exe /d /c <file>`, writing
   each observed status to `RCRESULT.TXT` on the results disk, then shuts the guest down.
5. Fails on the final asserting step when the statuses do not match the expected
   Windows behaviour.

The nightly debug build's installed boot menu defaults to `/DEBUG` on COM1. In
this bare QEMU setup, booting it without a debugger on COM1 hit a kernel
`STATUS_ASSERTION_FAILURE`; `scripts/kd_ack.py` answers KD packets on the
serial socket and continues the boot, so the build reaches first logon.

The control step expects `exit 5` to return 5, a missing command to return 1, and
a file that echoes to return 0. The asserting step expects `exit /b 7` to return
7, both as `cmd.exe /d /c EXITB.CMD` and as `cmd.exe /d /c call EXITB.CMD`. On
the affected builds those two cases return 0, so the asserting step is red while
setup and controls pass.

## Run locally

Requires Linux with `/dev/kvm`, QEMU, `7z`, `genisoimage`, `mkfs.vfat`, `mtools`, `qemu-img`, Python 3,
`curl`, and `sha256sum`:

```sh
mkdir -p work
curl -fSL -o work/reactos.7z https://iso.reactos.org/bootcd/reactos-bootcd-0.4.17-dev-1443-ga9f9b6b-x64-msvc-win-dbg.7z
echo '40fb3edf4d69ee9723c1faab3bb288a98367a77f8a73076966a086646c0871c7  work/reactos.7z' | sha256sum --check -
python3 scripts/prepare_iso.py work/reactos.7z work amd64
genisoimage -quiet -iso-level 1 -V RCTESTS -o work/test-cd.iso case-files
truncate -s 16M work/results.img
mkfs.vfat -F 16 -n RCRESULT work/results.img
printf 'results\r\n' > work/RCRESULT.TXT
mcopy -i work/results.img work/RCRESULT.TXT ::
qemu-img create -f qcow2 work/install.qcow2 20G
python3 scripts/kd_ack.py "$XDG_RUNTIME_DIR/qemu-serial.sock" work/kd-text.log &
kd_pid=$!
until [ -f "$XDG_RUNTIME_DIR/qemu-serial.sock.ready" ]; do sleep 0.1; done
qemu-system-x86_64 \
  -accel kvm -cpu qemu64 -machine pc -m 2048 -smp 1 \
  -drive file=work/install.qcow2,format=qcow2,if=ide,index=0 \
  -drive file=work/results.img,format=raw,if=ide,index=1 \
  -drive file=work/boot.iso,media=cdrom,readonly=on,if=ide,index=2 \
  -drive file=work/test-cd.iso,media=cdrom,readonly=on,if=ide,index=3 \
  -boot order=cd -display none -monitor none -parallel none \
  -serial unix:$XDG_RUNTIME_DIR/qemu-serial.sock \
  -netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
  -chardev null,id=ch0 -device virtio-serial-pci \
  -device virtserialport,chardev=ch0,name=org.qemu.guest_agent.0 \
  -usb -device usb-tablet \
  > work/qemu-stdout.log 2> work/qemu-stderr.log
wait "$kd_pid"
mcopy -i work/results.img ::RCRESULT.TXT work/RCRESULT.TXT
cat work/RCRESULT.TXT
```

On the affected build `RCRESULT.TXT` contains:

```text
results-start
direct-exit-b=0
direct-exit=5
direct-fail=1
direct-ok=0
call-exit-b=0
results-end
done-marker-ROSTEST
```

## Disclosure

This reproduction repository and its scripts were prepared with AI coding
assistant help for the repository owner to review and use in the report.
