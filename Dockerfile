FROM python:3.11-slim

WORKDIR /app

# (Optional but useful) Make sure output dir exists even if you don't mount it
RUN mkdir -p /app/out

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Health: prediction file exists, is non-empty, and was modified in last 2 minutes
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD sh -lc 'test -s /app/out/live_predictions.csv && find /app/out/live_predictions.csv -mmin -2 | grep -q .'

# Allows: docker run enso-backend --interval 5 ... (override args easily)
ENTRYPOINT ["python","-m","enso_streaming.main"]

# Default arguments (assumes you mount /app/data and /app/out)
CMD ["--model","/app/data/linear_lag.joblib", \
     "--sst_path","/app/data/sst.mon.mean.trefadj.anom.1880to2018.nc", \
     "--enso_path","/app/data/nino34.long.anom.data.txt", \
     "--start","2007-01-01", \
     "--end","2017-12-31", \
     "--lead","1", \
     "--max_lag","15", \
     "--interval","10", \
     "--out_csv","/app/out/live_predictions.csv"]


# To build and run the Docker container, use the following commands:

# Build the Docker image 
# ---
# docker build -t enso-backend .


# Run the Docker container
# ---
# docker run -d --restart unless-stopped `
#   -v ${PWD}\data:/app/data `
#   -v ${PWD}\out:/app/out `
#   --name enso-backend `
#   enso-backend



# # confirm the container sees the mounted files
# docker exec -it enso-streamer ls -lh /app/data
# docker exec -it enso-streamer ls -lh /app/out
# # check the CSV is being written
# docker exec -it enso-streamer tail -n 5 /app/out/live_predictions.csv



# health commands
# docker ps
# docker ps -a
# docker logs enso-backend --tail 200
# docker logs -f enso-backend
# docker stats enso-backend
# docker top enso-backend
# docker inspect -f '{{.State.Status}}' enso-backend
# docker inspect -f '{{.State.Health.Status}}' enso-backend
# docker inspect -f '{{.RestartCount}}' enso-backend


# Login (only if the repo is private)
# docker login

# 2) Pull the image

# If you know the tag (example 1.0):

# docker pull aiberto/enso-backend:1.0

# docker run -d --restart unless-stopped `
#   --name enso-backend `
#   -v ${PWD}\data:/app/data:ro `
#   -v ${PWD}\out:/app/out `
#   aiberto/enso-backend:1.0
