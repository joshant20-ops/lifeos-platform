#!/bin/bash
# WD 4 TB qualification on specifically identified, blank operator-approved disk.
set -Eeuo pipefail
umask 077
D=/dev/disk/by-id/ata-WDC_WD40EFZZ-68CPAN0_WD-WX12DA6KKD29
W="$HOME/.local/state/ssd4-recovery/ssd3-qualification"
mkdir -p "$W"
chmod 700 "$W"
exec 9>"$W/job.lock"
flock -n 9
stage() { printf 'State: %s\nUpdated: %s\n' "$1" "$(date -Is)" > "$W/progress.tmp"; mv "$W/progress.tmp" "$W/progress.txt"; }
trap 'r=$?; stage "FAILED_OR_INTERRUPTED (exit $r)"; exit "$r"' ERR
guard() {
    test "$(hostname -s)" = TowerPC
    test -b "$D"
    test "$(lsblk -dn -o SERIAL "$D" | xargs)" = WD-WX12DA6KKD29
    test "$(lsblk -bdn -o SIZE "$D" | xargs)" = 4000787030016
    test "$(lsblk -nr -o TYPE "$D")" = disk
    test "$(lsblk -dn -o RO "$D" | xargs)" = 0
    test -z "$(lsblk -nr -o MOUNTPOINTS "$D" | tr -d '[:space:]')"
    test ! -e /dev/disk/by-id/ata-P3-2TB_9P50427000681
    test "$(sudo -n /usr/sbin/qm status 100)" = "status: stopped"
    test "$(sudo -n /usr/sbin/qm status 101)" = "status: stopped"
    local target node
    target=$(readlink -f "$D")
    node=$(basename "$target")
    test -z "$(ls -A "/sys/class/block/$node/holders")"
    for vm in 100 101 102; do
        local cfg
        cfg=$(sudo -n /usr/sbin/qm config "$vm")
        if printf '%s\n' "$cfg" | grep -F -e "$D" -e "$target" -e 'WD-WX12DA6KKD29' >/dev/null; then
            echo "A VM configuration references the test device"; return 1
        fi
    done
}
smart_health() {
    sudo -n /usr/sbin/smartctl -H -A "$D" > "$1"
    grep -q 'overall-health self-assessment test result: PASSED' "$1"
    awk '$1==5||$1==197||$1==198||$1==199 {seen++; if($10!=0) bad=1} END {exit !(seen==4 && !bad)}' "$1"
}
run_selftest() {
    local kind=$1 label=$2 maxwait=$3
    guard
    stage "SMART $kind self-test"
    sudo -n /usr/sbin/smartctl -t "$kind" "$D" > "$W/smart-$kind-start.log"
    sleep 15
    local deadline=$((SECONDS+maxwait))
    while true; do
        sudo -n /usr/sbin/smartctl -c "$D" > "$W/smart-$kind-progress.tmp"
        mv "$W/smart-$kind-progress.tmp" "$W/smart-$kind-progress.txt"
        if ! grep -qi 'Self-test routine in progress' "$W/smart-$kind-progress.txt"; then break; fi
        if test "$SECONDS" -ge "$deadline"; then echo "SMART test exceeded bounded wait"; return 1; fi
        sleep 60
    done
    sudo -n /usr/sbin/smartctl -l selftest "$D" > "$W/smart-$kind-result.log"
    grep -E "^# *1 +\${label} +offline +Completed without error" "$W/smart-$kind-result.log"
    smart_health "$W/smart-$kind-health.log"
    echo "SMART_\${kind}_PASS=YES"
}
guard
test ! -e "$W/qualification-started"
# Recheck every signature before deliberately overwriting the new disk.
signatures=$(sudo -n /usr/sbin/wipefs --no-act "$D")
test -z "$signatures"
smart_health "$W/smart-baseline.log"
touch "$W/qualification-started"
stage "STARTING"
run_selftest short Short 900
guard
test -z "$(sudo -n /usr/sbin/wipefs --no-act "$D")"
stage "FULL DISK WRITE/READ surface test"
# Single random-pattern write and read check of all 976754646 4 KiB blocks.
# No force flag. Do not run on any disk with a signature, partition, mount or holder.
if sudo -n -l /usr/sbin/badblocks -wsv -b 4096 -c 4096 -t random "$D" >/dev/null 2>&1; then
    sudo -n /usr/sbin/badblocks -wsv -b 4096 -c 4096 -t random "$D" > "$W/badblocks.log" 2>&1
else
    sudo -n /usr/sbin/badblocks -wsv -b 4096 -t random "$D" > "$W/badblocks.log" 2>&1
fi
grep -q 'Pass completed, 0 bad blocks found. (0/0/0 errors)' "$W/badblocks.log"
echo FULL_SURFACE_WRITE_READ_PASS=YES
smart_health "$W/smart-after-write.log"
run_selftest long Extended 36000
guard
sudo -n /usr/sbin/smartctl -x "$D" > "$W/smart-final.log"
smart_health "$W/smart-final-health.log"
stage "QUALIFICATION PASSED"
echo QUALIFICATION_PASSED=YES
