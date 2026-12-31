
# Frontend Build Stage
FROM node:22-alpine AS frontend-build

WORKDIR /frontend

COPY frontend/package*.json ./

RUN npm ci

COPY frontend/ .

RUN npm run build


# Backend and Frontend Runtime
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    nginx \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

# Install Backend Dependencies
COPY backend/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy Backend Application
COPY backend/ .

# Copy Frontend Build
COPY --from=frontend-build /frontend/dist /usr/share/nginx/html

# Nginx Configuration
RUN printf '%s\n' \
'server {' \
' listen 80;' \
' server_name _;' \
' root /usr/share/nginx/html;' \
' index index.html;' \
' location /api/ {' \
'  proxy_pass http://127.0.0.1:8000;' \
'  proxy_set_header Host $host;' \
' }' \
' location / {' \
'  try_files $uri $uri/ /index.html;' \
' }' \
'}' > /etc/nginx/sites-available/default

# Supervisor Configuration
RUN printf '%s\n' \
'[supervisord]' \
'nodaemon=true' \
'' \
'[program:backend]' \
'command=uvicorn main:app --host 0.0.0.0 --port 8000' \
'directory=/app' \
'autostart=true' \
'autorestart=true' \
'' \
'[program:nginx]' \
'command=nginx -g "daemon off;"' \
'autostart=true' \
'autorestart=true' \
> /etc/supervisor/conf.d/foodbridge.conf

EXPOSE 80

CMD ["supervisord", "-c", "/etc/supervisor/supervisord.conf"]
