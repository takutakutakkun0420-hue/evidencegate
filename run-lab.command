#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
umask 077
if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--repeat-kind" ]; }; then
  echo 'Usage: bash run-lab.command [--repeat-kind]' >&2
  exit 2
fi
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
  for bin in /opt/homebrew/opt/python@3.12/libexec/bin /usr/local/opt/python@3.12/libexec/bin; do
    if [ -x "$bin/python3" ]; then export PATH="$bin:$PATH"; break; fi
  done
fi
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null || { echo 'Python 3.11+ required. Select Python 3.12 on PATH.'; exit 1; }
python3 -B replay.py
command -v kind >/dev/null || { echo 'Missing kind'; exit 1; }
command -v kubectl >/dev/null || { echo 'Missing kubectl'; exit 1; }
docker compose version
case "${DOCKER_HOST:-unix://}" in unix://*) ;; *) echo "Local Docker only"; exit 1;; esac
case "$(docker context inspect --format '{{.Endpoints.docker.Host}}')" in unix://*) ;; *) echo "Local Docker only"; exit 1;; esac
docker info >/dev/null || { echo "Start your local Docker engine and retry."; exit 1; }
dest="$(mktemp -d "$PWD/field-run.XXXXXXXX")"
echo "Logs: $dest"
if [ "${1:-}" = "--repeat-kind" ]; then
  # Keep the child directory empty until Python validates it.
  mkdir "$dest/captures"
  python3 -B repeat_kind.py "$dest/captures" 2>&1 | tee "$dest/repeat.log"
  exit 0
fi
docker compose -p "eg$(basename "$dest" | shasum | cut -c1-12)" -f frozen/compose.yaml --profile process run --rm --build observe 2>&1 | tee "$dest/compose.log"
python3 -B field/kind_lab.py --create-disposable-kind "$dest/kind" 2>&1 | tee "$dest/kind.log"
