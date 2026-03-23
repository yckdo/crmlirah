# GED LIRA Corp - PRD (Product Requirements Document)

## Vue d'ensemble
**Projet**: GED LIRA Corp - Système de Gestion Électronique de Documents Sécurisé
**Date de création**: 28/02/2026
**Version**: 1.0.0 MVP

## Personas
- **Administrateur GED**: Gestionnaire de documents qui upload, gère les autorisations et génère les liens sécurisés
- **Destinataire**: Personne autorisée à consulter un document via lien temporaire

## Core Requirements (Statiques)
1. **Authentification Admin JWT** - Connexion sécurisée avec tokens
2. **Gestion des Documents** - Upload, listing, soft delete avec stockage privé
3. **Autorisations de lecture** - Workflow pending → approved/rejected
4. **Liens sécurisés temporaires** - Tokens avec expiration (1H/48H) et limite d'usage (1-3)
5. **Traçabilité complète** - Logs d'accès avec IP, User-Agent, statut

## Stack Technique
- **Backend**: FastAPI + SQLAlchemy + PostgreSQL
- **Frontend**: React + Tailwind CSS + Shadcn/ui
- **Authentification**: JWT HS256 + bcrypt
- **Stockage**: Volume privé /data/private_docs

## Fonctionnalités Implémentées

### Module 1 - Auth Admin ✅
- [x] POST /api/v1/admin/login - Connexion
- [x] GET /api/v1/admin/me - Infos admin courant
- [x] Admin par défaut: admin/admin123

### Module 2 - Documents ✅
- [x] POST /api/v1/admin/documents - Upload (multipart)
- [x] GET /api/v1/admin/documents - Liste
- [x] DELETE /api/v1/admin/documents/{id} - Soft delete
- [x] Validation MIME + taille max 50MB
- [x] Slug unique généré automatiquement

### Module 3 - Autorisations ✅
- [x] POST /api/v1/admin/authorizations - Créer
- [x] GET /api/v1/admin/authorizations - Lister
- [x] PATCH /api/v1/admin/authorizations/{id} - Approuver/Rejeter

### Module 4 - Tokens ✅
- [x] POST /api/v1/admin/tokens - Générer
- [x] GET /api/v1/admin/tokens - Lister
- [x] DELETE /api/v1/admin/tokens/{id} - Révoquer
- [x] Expiration: 1H ou 48H
- [x] Usage max: 1, 2 ou 3

### Module 5 - Logs ✅
- [x] GET /api/v1/admin/logs - Historique accès
- [x] Statuts: success, expired, maxed, invalid

### Frontend ✅
- [x] Page de connexion
- [x] Dashboard avec statistiques
- [x] Page Documents avec upload
- [x] Page Autorisations avec workflow
- [x] Page Tokens avec génération
- [x] Page Logs avec filtres
- [x] Page publique /d/{token}

## Tests Passés
- 100% backend (16/16 tests)
- 95% frontend (fonctionnalités core OK)

## Backlog / P1-P2 Features
- [ ] P1: Multi-admin (CRUD admins)
- [ ] P1: Catégories de documents
- [ ] P1: Recherche avancée avec filtres
- [ ] P2: Notifications email (SendGrid)
- [ ] P2: Preview PDF inline
- [ ] P2: Export logs CSV/Excel
- [ ] P2: Thème clair/sombre toggle
- [ ] P3: Archivage automatique documents expirés
- [ ] P3: Statistiques avancées avec graphiques

## Prochaines étapes
1. Ajouter la gestion multi-admin
2. Implémenter les catégories de documents
3. Ajouter la recherche avancée
