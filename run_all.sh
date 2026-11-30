#!/usr/bin/env bash
set -euo pipefail

# cd to script directory (project root)
cd "$(dirname "$0")"

# Activate virtual environment
source venv/bin/activate

# Load environment variables from .env (ignore comments and empty lines)
export $(grep -v '^#' .env | xargs)

# Run Telegram bot + FastAPI server (single process via src.main)
echo "[INFO] Starting NexusLoad Bot & FastAPI server..."
exec python -m src.main
