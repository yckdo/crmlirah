FROM python:3.12-slim

# Définir le dossier de travail
WORKDIR /app

# Copier les dépendances
COPY requirements.txt .

# Installer les dépendances
RUN pip install --no-cache-dir -r requirements.txt

# Copier le reste du code backend
COPY . .

# Lancer FastAPI
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]app  requirements.txt  server.pyFROM python:3.12-slim

# Définir le dossier de travail
WORKDIR /app

# Copier les dépendances
COPY requirements.txt .

# Installer les dépendances
RUN pip install --no-cache-dir -r requirements.txt

# Copier le reste du code backend
COPY . .

# Lancer FastAPI
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
