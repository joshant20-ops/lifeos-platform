#!/bin/bash
set -Eeuo pipefail
test "$(hostname -s)" = TowerPC
test "$(id -un)" = joshan
W="$HOME/.local/state/ssd4-recovery"
M=/mnt/ssd4-verified
test "$(readlink -f /dev/disk/by-id/ata-P3-2TB_9P50427000681)" = /dev/sdb
test "$(lsblk -dn -o SERIAL /dev/sdb | xargs)" = 9P50427000681
test "$(lsblk -bdn -o SIZE,RO /dev/sdb | xargs)" = "2048408248320 1"
test "$(lsblk -dn -o MODEL /dev/sdb | xargs)" = P3-2TB
test "$(lsblk -dn -o RO /dev/sdb1 | xargs)" = 1
test "$(lsblk -bdn -o SIZE,RO /dev/nbd0 | xargs)" = "2048407149568 0"
test "$(findmnt -n -o SOURCE --mountpoint /mnt/ssd4-repair)" = /dev/loop0
test "$(sudo -n /usr/sbin/qm status 100)" = "status: stopped"
test "$(sudo -n /usr/sbin/qm status 101)" = "status: stopped"
! mountpoint -q "$M"
sudo -n /usr/bin/qemu-img info -U --output=json /mnt/ssd4-repair/repair.qcow2 | python3 -c 'import json,os,sys;d=json.load(sys.stdin);assert d["format"]=="qcow2";assert os.path.realpath(d["backing-filename"])=="/dev/sdb1";assert d["virtual-size"]==2048407149568'
pid=$(cat /sys/class/block/nbd0/pid)
[[ "$pid" =~ ^[0-9]+$ ]]
sudo -n /usr/bin/cat "/proc/$pid/cmdline" | tr '\0' '\n' | grep -Fxq /mnt/ssd4-repair/repair.qcow2
sudo -n /usr/sbin/dumpe2fs -h /dev/nbd0 2>/dev/null | grep -Eq '^Filesystem state:[[:space:]]+clean$'
sudo -n /usr/bin/mount -t ext4 -o ro,noload,nosuid,nodev,noexec /dev/nbd0 "$M"
trap 'sudo -n /usr/bin/umount "$M"' EXIT
exec_status=0
nice -n 10 python3 "$W/residual-backup.py" run || exec_status=$?
exit "$exec_status"
