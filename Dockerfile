FROM python:3.12-slim

# Install Graphviz (dot) and a tiny init helper
RUN apt-get update && apt-get install -y --no-install-recommends \
    graphviz \
    tini \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps
COPY requirements.txt .
COPY org.csv .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app
COPY app.py .
COPY templates ./templates

EXPOSE 8000

# Run as an unprivileged user (optional but good practice)
RUN useradd -m appuser
USER appuser

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "app.py"]