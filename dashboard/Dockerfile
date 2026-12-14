FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 80

# 1 seul worker obligatoire pour éviter plusieurs clients MQTT avec le même client_id
CMD ["gunicorn", "-w", "1", "--threads", "4", "-b", "0.0.0.0:80", "app:app"]