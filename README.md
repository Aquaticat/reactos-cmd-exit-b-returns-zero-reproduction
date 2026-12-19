# ReactOS cmd /c file.cmd exit /b 7 status reproduction

Reproduces one defect in ReactOS's `cmd.exe` on nightly build
`0.4.17-dev-1443-ga9f9b6b`
(commit `a9f9b6b3564265852255ed984eca1db303a785bb`,
`reactos-bootcd-0.4.17-dev-1443-ga9f9b6b-x64-msvc-win-dbg`):

`cmd.exe /d /c <file>` returns status 0 when the command file ends with
`exit /b 7`, where Windows returns 7.

This repository supports the upstream report titled
"cmd: `cmd /c file.cmd` returns 0 when the batch file ends with `exit /b 7`"
prepared for ReactOS Jira (project CORE, Shell component, cmd module).

## Pinned input

- URL: <https://iso.reactos.org/bootcd/reactos-bootcd-0.4.17-dev-1443-ga9f9b6b-x64-msvc-win-dbg.7z>
- SHA-256: `40fb3edf4d69ee9723c1faab3bb288a98367a77f8a73076966a086646c0871c7`

## What the workflow does

The GitHub Actions workflow `Reproduce cmd /c file.cmd exit /b 7 status` runs on
`ubuntu-24.04` with KVM access:

1. Downloads and checks the pinned ReactOS nightly archive by SHA-256.
2. Patches the boot ISO's `freeldr.ini` and `amd64/unattend.inf` in place so
   setup installs unattended to the first disk, with no key pressed.
3. Builds a small ISO with `MVMSETUP.CMD` and four command files, plus a FAT
   results disk holding `RCRESULT.TXT`.
4. Boots the patched ISO under QEMU with `-accel kvm -cpu host`, installs
   ReactOS, and at first logon runs the command files through
   `cmd.exe /d /c <file>`, writing each observed status to `RCRESULT.TXT`, then
   shuts the guest down.
5. Fails on the final asserting step when the statuses do not match the expected
   Windows behaviour.

The control step expects `exit 5` to return 5, a missing command to return 1, and
a file that echoes to return 0. The asserting step expects `exit /b 7` to return
7, both when run directly as `cmd.exe /d /c EXITB.CMD` and as
`cmd.exe /d /c call EXITB.CMD`. On the affected build the direct and `call` cases
return 0, so the asserting step is red while setup and controls pass.

## Run locally

Requires Linux with `/dev/kvm`, QEMU, `7z`, `genisoimage`, `dosfstools`, `mtools`,
Python 3, `curl`, and `sha256sum`:

```sh
mkdir -p work
curl -fSL -o work/reactos.7z https://iso.reactos.org/bootcd/reactos-bootcd-0.4.17-dev-1443-ga9f9b6b-x64-msvc-win-dbg.7z
echo '40fb3edf4d69ee9723c1faab3bb288a98367a77f8a73076966a086646c0871c7  work/reactos.7z' | sha256sum --check -
python3 scripts/prepare_iso.py work/reactos.7z work
genisoimage -quiet -iso-level 1 -V RCTESTS -o work/test-cd.iso test-cd
truncate -s 16M work/results.img
mkfs.vfat -F 16 -n RCRESULT work/results.img
printf 'results\r\n' > work/RCRESULT.TXT
mcopy -i work/results.img work/RCRESULT.TXT ::RCRESULT.TXT
qemu-img create -f qcow2 work/install.qcow2 8G
timeout --signal=TERM --kill-after=30 900 \
  qemu-system-x86_64 \
    -accel kvm -cpu host -machine pc -m 3072 -smp 2 \
    -drive file=work/install.qcow2,format=qcow2,if=ide,index=0 \
    -drive file=work/results.img,format=raw,if=ide,index=1 \
    -drive file=work/boot.iso,media=cdrom,readonly=on,if=ide,index=2 \
    -drive file=work/test-cd.iso,media=cdrom,readonly=on,if=ide,index=3 \
    -boot order=cd -display none -serial none -monitor none -nic none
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
```

## Disclosure

This reproduction repository and its scripts were prepared with AI coding
assistant help for the repository owner to review and use in the report.
