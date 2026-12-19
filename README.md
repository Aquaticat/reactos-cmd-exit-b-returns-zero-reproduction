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

The GitHub Actions workflow `Reproduce cmd /c file.cmd exit /b 7 status` runs
two jobs on `ubuntu-26.04`: the nightly x64 debug build under QEMU 11.1.4 TCG,
because KVM on the AMD EPYC GitHub runner nested under Hyper-V booted the
packaged nightly into an unrelated `ntoskrnl.exe` assertion, and the
`0.4.16-release` i386 build under KVM. The workflow builds the `Dockerfile`
image (Arch Linux with QEMU 11.1.4, `7z`, `mtools`, and Python 3) and runs the
QEMU commands inside it, because the hosted runner's QEMU 10.2.1 TCG boot did
not reach first logon within 900 seconds. Each job logs the runner CPU and
loaded KVM module and:

1. Downloads its pinned archive and checks it by SHA-256.
2. Patches the boot ISO's `freeldr.ini` and `amd64/unattend.inf` or
   `i386/unattend.inf` in place, so setup installs unattended to the first disk
   with no key pressed.
3. Runs text-mode setup on a 10 GB raw IDE disk with `-no-reboot`, so QEMU
   exits when setup requests its reboot.
4. Replaces `C:\freeldr.ini` on the installed disk with a `/NODEBUG` boot menu
   and copies `MVMSETUP.CMD` and the command files under test to `C:\`, using
   mtools on the disk's FAT partition.
5. Boots the installed disk alone, completes the GUI setup, and at first logon
   runs the command files through `cmd.exe /d /c <file>`, writing each observed
   status to `C:\RCRESULT.TXT`, then shuts the guest down.
6. Copies `C:\RCRESULT.TXT` to the runner and fails on the final asserting step
   when the statuses do not match the expected Windows behaviour.

The control step expects `exit 5` to return 5, a missing command to return 1, and
a file that echoes to return 0. The asserting step expects `exit /b 7` to return
7, both as `cmd.exe /d /c EXITB.CMD` and as `cmd.exe /d /c call EXITB.CMD`. On
the affected builds those two cases return 0, so the asserting step is red while
setup and controls pass.

## Run locally

Requires Linux with QEMU 11.1.4, `7z`, `mtools`, `qemu-img`, Python 3, `curl`,
and `sha256sum`; the nightly commands below use TCG, while KVM needs `/dev/kvm`.
The workflow runs the same commands inside the `Dockerfile` container:

```sh
mkdir -p work
curl -fSL -o work/reactos.7z https://iso.reactos.org/bootcd/reactos-bootcd-0.4.17-dev-1443-ga9f9b6b-x64-msvc-win-dbg.7z
echo '40fb3edf4d69ee9723c1faab3bb288a98367a77f8a73076966a086646c0871c7  work/reactos.7z' | sha256sum --check -
python3 scripts/prepare_iso.py work/reactos.7z work amd64
truncate -s 10G work/install.img
timeout --signal=TERM --kill-after=10 900 qemu-system-x86_64 \
  -nodefaults -machine pc,accel=tcg -cpu Nehalem -smp 1 -m 2048 \
  -serial none -nic user,model=virtio-net-pci -vga std -display none -monitor none \
  -drive file=work/install.img,format=raw,if=ide,index=0 \
  -drive file=work/boot.iso,media=cdrom,readonly=on,if=ide,index=2 \
  -boot order=c,once=d -no-reboot
python3 scripts/patch_installed_loader.py work/install.img case-files
qemu-system-x86_64 \
  -nodefaults -machine pc,accel=tcg -cpu Nehalem -smp 1 -m 3072 \
  -serial none -nic user,model=virtio-net-pci -vga std -display none -monitor none \
  -drive file=work/install.img,format=raw,if=ide,index=0 \
  -boot order=c
python3 scripts/read_results.py work/install.img work/RCRESULT.TXT
cat work/RCRESULT.TXT
```

The local boot runs until the guest shuts down; press Ctrl+C if the guest does
not power off after writing `C:\RCRESULT.TXT`.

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
