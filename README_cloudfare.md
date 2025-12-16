0) SSH into the Pi (from your laptop)
ssh pi@109.117.81.145

A) RUN THE API (port 8000) + expose with Cloudflare
Terminal A (API)
cd /home/pi/Desktop/IA_Course

# activate venv (pick the one that exists)
source venv/bin/activate 2>/dev/null || source .venv/bin/activate

# set env (absolute paths)
export START="2007-01-01"
export END="2017-12-31"
export LEAD="1"
export MAX_LAG="15"
export INTERVAL="10"

export SST_PATH="/home/pi/Desktop/IA_Course/data/sst.mon.mean.trefadj.anom.1880to2018.nc"
export ENSO_PATH="/home/pi/Desktop/IA_Course/data/nino34.long.anom.data.txt"
export MODEL_PATH="/home/pi/Desktop/IA_Course/data/linear_lag.joblib"
export OUT_CSV="/home/pi/Desktop/IA_Course/out/live_predictions.csv"

mkdir -p /home/pi/Desktop/IA_Course/out

# IMPORTANT: bind to 127.0.0.1 when using Cloudflare quick tunnel
python -m uvicorn enso_streaming.api:app --host 127.0.0.1 --port 8000


✅ Test in the same terminal:

curl -s http://127.0.0.1:8000/health

Terminal B (Cloudflare tunnel for API)
cloudflared tunnel --url http://127.0.0.1:8000


✅ The public link is the one printed like:
https://xxxxx.trycloudflare.com

Test from anywhere:

https://xxxxx.trycloudflare.com/health

https://xxxxx.trycloudflare.com/tail?n=5

B) RUN STREAMLIT (use another port, e.g. 8502) + expose with Cloudflare
Terminal A (Streamlit)
cd /home/pi/Desktop/IA_Course
source venv/bin/activate 2>/dev/null || source .venv/bin/activate

# bind to localhost for tunneling
streamlit run stream_infer.py \
  --server.address 127.0.0.1 \
  --server.port 8502 \
  --server.headless true


✅ Test locally:

curl -I http://127.0.0.1:8502

Terminal B (Cloudflare tunnel for Streamlit)
cloudflared tunnel --url http://127.0.0.1:8502


✅ Use the printed public URL in your browser.

C) FREE / KILL PORTS (if something is stuck)
See what is listening
sudo ss -lntp | egrep ':(8000|8501|8502)\b' || echo "No listeners on 8000/8501/8502"

Kill whatever is using a port
sudo fuser -k 8000/tcp || true
sudo fuser -k 8502/tcp || true

D) CLOSE ALL CLOUDFLARED TUNNELS
ps aux | grep cloudflared | grep -v grep
sudo pkill -f "cloudflared tunnel" || true
pgrep -a cloudflared || echo "OK: no cloudflared running"