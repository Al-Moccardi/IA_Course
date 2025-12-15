1) Start the API (local-only, safer)

SSH into the Pi and run:

cd /home/pi/Desktop/IA_Course
source venv/bin/activate

# optional: set paths (only if your api.py relies on env vars)
export START="2007-01-01"
export END="2017-12-31"
export LEAD="1"
export MAX_LAG="15"
export INTERVAL="10"
export SST_PATH="/home/pi/Desktop/IA_Course/data/sst.mon.mean.trefadj.anom.1880to2018.nc"
export ENSO_PATH="/home/pi/Desktop/IA_Course/data/nino34.long.anom.data.txt"
export MODEL_PATH="/home/pi/Desktop/IA_Course/data/linear_lag.joblib"
# export OUT_CSV="/home/pi/Desktop/IA_Course/out/live_predictions.csv"

python -m uvicorn enso_streaming.api:app --host 127.0.0.1 --port 8000

Test on the Pi:
curl http://127.0.0.1:8000/health


Leave this terminal running.

2) Create the Cloudflare public tunnel for the API

Open a second SSH session and run:

cloudflared tunnel --url http://127.0.0.1:8000


It prints a URL like:
https://xxxx.trycloudflare.com

That is your API public base URL.

Test from any device:

Open in browser or:

curl https://xxxx.trycloudflare.com/health


Useful endpoints:

https://xxxx.trycloudflare.com/health

https://xxxx.trycloudflare.com/docs

https://xxxx.trycloudflare.com/tail?n=5

https://xxxx.trycloudflare.com/latest

Leave this terminal running too.