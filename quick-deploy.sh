#!/bin/bash
# Quick deploy - copy and paste this entire block into your GCP SSH terminal

cd $HOME && \
git clone https://github.com/MastaTrill/AileadBooking.git && \
cd AileadBooking && \
python3 -m venv venv && \
source venv/bin/activate && \
pip install -r requirements.txt -q && \
nohup uvicorn main:app --host 0.0.0.0 --port 8080 > app.log 2>&1 &

echo "Done! Wait 30 seconds, then go to http://35.184.251.15:8080"
