#!/bin/bash
set -euo pipefail

PROJECT_DIR="$HOME/AileadBooking"
VENV_DIR="$PROJECT_DIR/venv"
USER_NAME=$(whoami)

echo "=== AIFlow Deployment ==="

# Update and install dependencies
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv git curl

# Clone or update code
mkdir -p "$PROJECT_DIR"
cd "$PROJECT_DIR"

if [ -d .git ]; then
    git pull origin main
else
    git clone https://github.com/MastaTrill/AileadBooking.git .
fi

# Create virtual environment
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install -r requirements.txt

# Create .env if not exists
if [ ! -f .env ]; then
    cp .env.example .env
    echo "⚠️  Created .env - please add your API keys!"
fi

# Install Caddy for HTTPS
curl -1sLf https://getcaddy.com | bash

# Create Caddyfile
sudo tee /etc/caddy/Caddyfile > /dev/null <<EOF
$(echo $APP_DOMAIN | sed 's/.*/&/') {
    reverse_proxy localhost:8080
}
EOF

# Create systemd service
echo "[Unit]
Description=AIFlow AI Assistant
After=network.target

[Service]
Type=simple
User=$USER_NAME
WorkingDirectory=$PROJECT_DIR
EnvironmentFile=$PROJECT_DIR/.env
ExecStart=$VENV_DIR/bin/uvicorn main:app --host 0.0.0.0 --port 8080
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target" | sudo tee /etc/systemd/system/aiflow.service

sudo systemctl daemon-reload
sudo systemctl enable aiflow
sudo systemctl restart aiflow

echo "✅ Deployment Complete!"
echo "App running at http://35.184.251.15:8080"
echo "Check logs: sudo journalctl -u aiflow -f"
