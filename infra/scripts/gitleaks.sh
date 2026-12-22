#!/usr/bin/env bash
set -euo pipefail
# Gitleaks 8.24.3. Keep the repository read-only and redact all findings.
# A linked worktree's .git file points at the common repository outside /repo.
mounts=()
if [[ -f .git ]]; then
  common="$(git rev-parse --path-format=absolute --git-common-dir)"
  mounts=(-v "$common:$common:ro")
fi
docker run --rm --network none "${mounts[@]}" -v "$PWD:/repo:ro" -w /repo \
  -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo \
  zricethezav/gitleaks@sha256:e1b35e12a8c6fa8901f060459cfb6b2fc4c484d3afbe3b029733a3bbfab07055 \
  git --redact --no-banner "$@"
