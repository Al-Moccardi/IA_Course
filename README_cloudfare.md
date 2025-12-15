# Deploy Streamlit app in a Server

0) SSH into the Pi
ssh pi@109.117.81.145

1) Start Streamlit (bind locally; tunnel will reach it)
cd /home/pi/Desktop/IA_Course

## activate venv if you use one
source venv/bin/activate 2>/dev/null || true
source .venv/bin/activate 2>/dev/null || true

## run Streamlit on localhost:8501 (recommended for tunneling)
streamlit run stream_infer.py \
  --server.address 127.0.0.1 \
  --server.port 8501 \
  --server.headless true


Leave this running in this terminal.

Open a second SSH session for the tunnel.

2) Install cloudflared on the Pi

In the second SSH session:

cd ~
ARCH="$(uname -m)"

# pick the right package for your CPU
if [ "$ARCH" = "aarch64" ]; then
  URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb"
elif [ "$ARCH" = "armv7l" ] || [ "$ARCH" = "armv6l" ]; then
  URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm.deb"
else
  echo "Unsupported arch: $ARCH"
  exit 1
fi

wget -O cloudflared.deb "$URL"
sudo apt update
sudo apt install -y ./cloudflared.deb
cloudflared --version

3) Create the public HTTPS link (Quick Tunnel)
cloudflared tunnel --url http://127.0.0.1:8501



4) kill and free the port 

sudo fuser -k 8501/tcp


# Commands on the Raspberry Pi (named tunnel + custom hostname)
1) Make sure Streamlit is running locally

In one terminal:

cd /home/pi/Desktop/IA_Course
source venv/bin/activate 2>/dev/null || true
source .venv/bin/activate 2>/dev/null || true

streamlit run stream_infer.py --server.address 127.0.0.1 --server.port 8501 --server.headless true

2) Login to Cloudflare (creates cert)

In another terminal:

cloudflared tunnel login


It will print a URL. Open it on your PC, login, and select your domain.

3) Create a named tunnel
cloudflared tunnel create enso-poc
cloudflared tunnel list
ls -lah ~/.cloudflared


You will see a *.json credentials file.

4) Route a hostname to the tunnel

Pick a hostname like: enso.enso-poc.com (recommended)

cloudflared tunnel route dns enso-poc enso.enso-poc.com

5) Create config file
nano ~/.cloudflared/config.yml


Paste (replace <UUID> with your json filename UUID):

tunnel: enso-poc
credentials-file: /home/pi/.cloudflared/<UUID>.json

ingress:
  - hostname: enso.enso-poc.com
    service: http://127.0.0.1:8501
  - service: http_status:404

6) Run the tunnel (this makes your domain work)
cloudflared tunnel run enso-poc




# RUN the API

cd /home/pi/Desktop/IA_Course
source venv/bin/activate 2>/dev/null || true
source .venv/bin/activate 2>/dev/null || true

### IMPORTANT: set absolute paths or correct relative paths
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

uvicorn enso_streaming.api:app --host 0.0.0.0 --port 8000



# Close ALL Cloudflare tunnels (and their metrics port)
See what’s running
ps aux | grep cloudflared | grep -v grep

Kill every cloudflared tunnel
sudo pkill -f "cloudflared tunnel" || true

Confirm nothing is left
pgrep -a cloudflared || echo "OK: no cloudflared running"

# (Optional) Stop API + Streamlit too

Only do this if you want to stop them:

sudo pkill -f "uvicorn enso_streaming.api:app" || true
sudo pkill -f "streamlit run" || true


Verify:

sudo ss -lntp | egrep ':(8000|8501|8502)\b' || echo "OK: API/UI ports not listening"