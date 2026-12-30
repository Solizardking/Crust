# Keeps the Devnet test market open. Build it from the repository root:
#   docker build -f research/percolator-oracle/m28/keeper/Dockerfile -t crust-keeper .
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
COPY research/percolator-oracle/m28/keeper/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements.lock \
    && useradd --system --uid 10001 --shell /usr/sbin/nologin crust \
    && install -d -o crust /data

# The code belongs to root, so the service cannot change it. It writes only its own Devnet wallet, to /data.
WORKDIR /app
COPY research/percolator-oracle/m28/keeper/keeper.py research/percolator-oracle/m28/keeper/fees.py research/percolator-oracle/m28/keeper/market.json research/percolator-oracle/m27/positions.py /app/
USER 10001
EXPOSE 8080
CMD ["python3", "keeper.py", "--data", "/data"]
