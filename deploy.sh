#!/bin/bash
set -euo pipefail

PROJECT_DIR="$HOME/leadbot"
VENV_DIR="$PROJECT_DIR/venv"
USER_NAME=$(whoami)

sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv git curl

mkdir -p "$PROJECT_DIR"
cd "$PROJECT_DIR"
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install fastapi uvicorn twilio google-generativeai python-dotenv playwright uszipcode pytz requests jinja2
"$VENV_DIR/bin/playwright" install chromium
sudo "$VENV_DIR/bin/playwright" install-deps

echo "[Unit]
Description=MastaTrill Lead Booking Bot
After=network.target

[Service]
User=$USER_NAME
WorkingDirectory=$PROJECT_DIR
EnvironmentFile=$PROJECT_DIR/.env
ExecStart=$VENV_DIR/bin/python main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target" | sudo tee /etc/systemd/system/leadbot.service

sudo systemctl daemon-reload
sudo systemctl enable leadbot
sudo systemctl start leadbot

echo "✅ Deployment Complete! Your bot is now running in the background."
echo "💡 Use 'sudo journalctl -u leadbot -f' to watch the logs."
