#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Load optional .env file if user stores GEMINI_RAW_API_KEY / OPENAI_API_KEY locally
if [[ -f "$DIR/.env" ]]; then
  set -a
  source "$DIR/.env"
  set +a
fi

# Add local VM tool paths only when present (never override CI/system virtualenvs on PATH)
for extra_dir in /opt/nvm/current/bin /opt/pyenv/shims; do
  if [[ -d "$extra_dir" && ":$PATH:" != *":$extra_dir:"* ]]; then
    export PATH="$PATH:$extra_dir"
  fi
done

# Use python3 from active PATH (GitHub Actions setup-python, venv, or pyenv)
python3 "$DIR/src/run_daily.py" "$@"
