#!/usr/bin/env bash
# Retired legacy observer. It fabricated preflight PASS and inferred app releases
# from Docker image labels. Do not use this gateway path for deployment.
set -euo pipefail
echo 'MANAGED_UPDATE_HOLD=legacy observer disabled; use approved local native HA readback' >&2
exit 78
