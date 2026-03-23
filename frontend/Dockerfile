# ---- Stage 1: build React app (Node 20) ----
FROM node:20-alpine AS build

WORKDIR /app

# Injecte l'URL du backend au moment du build (CRA/CRACO)
ARG REACT_APP_BACKEND_URL
ENV REACT_APP_BACKEND_URL=$REACT_APP_BACKEND_URL

# Installer les dépendances de façon déterministe (lockfile)
COPY package*.json ./
RUN npm ci --no-fund --no-audit

# Copier le code
COPY . .

# Build de l'application
RUN npm run build

# ---- Stage 2: servir via nginx ----
FROM nginx:alpine
COPY --from=build /app/build /usr/share/nginx/html
EXPOSE 80
