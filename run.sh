#!/bin/bash
set -e
cd ~
rm -rf AileadBooking
git clone https://github.com/MastaTrill/AileadBooking.git
cd AileadBooking

# Create and activate venv
python3 -m venv venv
source venv/bin/activate

# Upgrade pip and install dependencies
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt --quiet

# Start the app in background
nohup uvicorn main:app --host 0.0.0.0 --port 8080 > app.log 2>&1 &

sleep 5
echo "Checking status..."
curl -s http://localhost:8080/ | head -1
echo "App started! Go to http://35.184.251.15:8080"
