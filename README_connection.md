ssh pi@109.117.81.145

sudo apt update && sudo apt upgrade -y
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER


exit
# SSH again
ssh pi@109.117.81.145


- docker --version
- docker ps


- git clone https://github.com/Al-Moccardi/IA_Course.git

<!-- . venv/bin/activate -->


<!-- 
cd /home/pi/Desktop/IA_Course
mkdir -p out -->

<!-- python3 -m enso_streaming.main \
  --model /home/pi/Desktop/IA_Course/data/linear_lag.joblib \
  --sst_path /home/pi/Desktop/IA_Course/data/sst.mon.mean.trefadj.anom.1880to2018.nc \
  --enso_path /home/pi/Desktop/IA_Course/data/nino34.long.anom.data.txt \
  --start 2007-01-01 \
  --end 2017-12-31 \
  --lead 1 \
  --max_lag 15 \
  --interval 10 \
  --out_csv /home/pi/Desktop/IA_Course/out/live_predictions.csv \
  --show_features -->



