#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Load optional .env file if user stores GEMINI_API_KEY / OPENAI_API_KEY locally
if [[ -f "$DIR/.env" ]]; then
  set -a
  source "$DIR/.env"
  set +a
fi

# Ensure node/pyenv/pipx binaries are on PATH when run from cron
export PATH="/opt/nvm/current/bin:/opt/pyenv/shims:/usr/local/bin:/usr/bin:/bin:$PATH"

python3 "$DIR/src/run_daily.py" "$@"
