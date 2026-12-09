#!/bin/sh
set -eu
command -v gitleaks >/dev/null 2>&1 || { echo "Install Gitleaks 8.30.1 first" >&2; exit 1; }
current=$(git config --get core.hooksPath || true)
if [ -n "$current" ] && [ "$current" != ".githooks" ]; then
  echo "Existing hooksPath detected; integrate .githooks/pre-commit with it manually" >&2
  exit 1
fi
git config --local core.hooksPath .githooks
git config --local fieldpick.gitleaksPath "$(command -v gitleaks)"
echo "Installed repository-local staged secret/privacy checks"
