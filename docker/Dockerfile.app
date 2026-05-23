FROM python:3.11-slim

WORKDIR /app

COPY requirements/requirements-app.txt requirements-app.txt
RUN pip install --no-cache-dir -r requirements-app.txt

COPY dns_fix.py .
COPY start.py .
COPY agent/ ./agent/
COPY static/ ./static/

CMD ["python", "start.py"]
