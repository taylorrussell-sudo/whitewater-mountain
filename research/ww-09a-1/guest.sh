#!/bin/bash
# Run from repo root, with extracted Debian guest packages in a new scratch directory.
set -eu -o pipefail
here=research/ww-09a-1
guest=${1:?fresh unpacked guest directory}
test -f "$guest/usr/bin/busybox"
mkdir "$guest"/{proc,sys,dev,tmp,root,trial}
git archive e553207b3b7eb48605aac194374d732154bb76dc mountain_service analysis deploy/pi poc index.html | tar -x -C "$guest/trial"
install -m755 "$here/guest-init" "$guest/init"
cd "$guest"
ln -s usr/bin bin
ln -s usr/lib lib
ln -s python3.13 usr/bin/python3
printf 'root:x:0:0::/root:/bin/sh\nnobody:x:65534:65534::/tmp:/bin/sh\n' >etc/passwd
printf 'root:x:0:\nnogroup:x:65534:\n' >etc/group
find usr trial -type d -exec chmod 755 {} +
find trial -type f -exec chmod a+r {} +
find init trial bin lib etc proc sys dev tmp root usr -path usr/lib/modules -prune -o -print0 |
  cpio -0 -o -H newc --owner=0:0 >ram.cpio
qemu=( -cpu max -accel tcg -smp 2 )
if [[ ${2:-} == virtual ]]; then
  qemu=( -cpu max,sve=off -icount shift=0 -accel tcg,thread=single -smp 1 )
fi
qemu-system-aarch64 -machine virt "${qemu[@]}" -m 4096 -nodefaults -nic none \
  -display none -serial stdio -no-reboot -kernel boot/vmlinuz-*16k -initrd ram.cpio \
  -append 'console=ttyAMA0 quiet panic=1 rdinit=/init'
