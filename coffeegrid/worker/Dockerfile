FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip

COPY worker.py .

CMD ["python", "-u", "worker.py"]
