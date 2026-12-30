# The read-only status page. Build it from the repository root:
#   docker build -f research/stack-status/Dockerfile -t crust-stack-status .
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
COPY research/stack-status/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements.lock \
    && useradd --system --uid 10001 --shell /usr/sbin/nologin crust \
    && install -d -o crust /data

# The code belongs to root, so the service cannot change it. It writes only its readings, to /data.
WORKDIR /app
COPY research/stack-status/collector.py research/stack-status/server.py research/stack-status/imperial.py research/stack-status/components.json /app/research/stack-status/
COPY research/stack-status/web /app/research/stack-status/web
COPY research/percolator-oracle/m27/positions.py /app/research/percolator-oracle/m27/
COPY research/percolator-oracle/m28/keeper/market.json /app/research/percolator-oracle/m28/keeper/
COPY site/tokens.css /app/site/
COPY site/fonts /app/site/fonts
COPY site/brand/crust-logo.svg site/brand/favicon.svg /app/site/brand/
USER 10001
EXPOSE 8080
CMD ["python3", "research/stack-status/server.py", "--data", "/data"]
