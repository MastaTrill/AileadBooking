#!/bin/bash
cd ~
git clone https://github.com/MastaTrill/AileadBooking.git
cd AileadBooking
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
nohup uvicorn main:app --host 0.0.0.0 --port 8080 > app.log 2>&1 &
echo "Started! Check http://35.184.251.15:8080 in 30 seconds"
