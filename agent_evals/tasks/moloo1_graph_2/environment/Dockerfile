FROM python:3.12-slim-bookworm

RUN python -m pip install --no-cache-dir pytest==9.1.1 networkx==3.4.2

WORKDIR /app
COPY links.txt /app/data/links.txt
COPY queries.csv /app/data/queries.csv
