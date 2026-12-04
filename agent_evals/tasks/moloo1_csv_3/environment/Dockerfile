FROM python:3.12-slim-bookworm

RUN python -m pip install --no-cache-dir pytest==9.1.1 pandas==2.2.3

WORKDIR /app
COPY donations.csv /app/data/donations.csv
