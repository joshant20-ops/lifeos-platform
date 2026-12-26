#!/usr/bin/env bash
# Retired privileged gateway entry point. The original managed runner will
# execute native Predbat updates only from its reviewed local installation.
set -euo pipefail
echo 'MANAGED_UPDATE_HOLD=legacy public gateway apply disabled; use approved local managed lifecycle' >&2
exit 78
