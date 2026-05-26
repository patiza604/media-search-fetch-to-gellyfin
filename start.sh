#!/bin/bash
# Run the media app accessible over WireGuard (10.90.90.1) and localhost.
# Kill any existing instance first.
pkill -f "uvicorn main:app" 2>/dev/null || true
sleep 1
cd "$(dirname "$0")"
.venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8090
