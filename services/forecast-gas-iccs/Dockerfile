# Build from the repository root:
#   docker build -f services/forecast-gas-iccs/Dockerfile -t forecast-gas-iccs .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# lightgbm needs OpenMP
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY services/forecast-gas-iccs/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

COPY forecasting/gas_poc ./forecasting/gas_poc
COPY services/forecast-gas-iccs/service ./service

ENTRYPOINT ["python", "service/run_service.py"]
