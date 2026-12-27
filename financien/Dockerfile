# Statische Tailscale-programma's voor het eigen adres (app-icoon op je gsm)
FROM tailscale/tailscale:v1.104.7 AS tailscale

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FINANCE_DATA=/data

WORKDIR /opt/financien
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --from=tailscale /usr/local/bin/tailscale /usr/local/bin/tailscaled /usr/local/bin/
COPY config.yaml .
COPY app ./app

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8099", "--no-proxy-headers"]
