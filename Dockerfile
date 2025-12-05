# Usar una imagen base de Python oficial (Slim es Debian)
FROM python:3.9-slim

# 1. Instalar dependencias del sistema básicas
RUN apt-get update && apt-get install -y \
    wget \
    curl \
    unzip \
    gnupg \
    --no-install-recommends

# 2. Descargar e instalar Google Chrome directamente
# (Esto evita el error de apt-key porque usamos el instalador oficial .deb)
RUN wget -q https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
RUN apt-get install -y ./google-chrome-stable_current_amd64.deb
RUN rm google-chrome-stable_current_amd64.deb

# 3. Limpiar archivos temporales para reducir peso
RUN apt-get clean && rm -rf /var/lib/apt/lists/*

# Configurar directorio de trabajo
WORKDIR /app

# Copiar archivos del proyecto
COPY . /app

# Instalar dependencias de Python
RUN pip install --no-cache-dir -r requirements.txt

# Exponer el puerto
ENV PORT=5000

# Comando para iniciar la aplicación usando Gunicorn
CMD gunicorn --bind 0.0.0.0:$PORT servidor:app --timeout 120
