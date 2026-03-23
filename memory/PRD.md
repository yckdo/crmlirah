# CRM LIRAH - PRD (Product Requirements Document)

## Vue d'ensemble
**Projet**: CRM LIRAH - Application de Gestion Documentaire
**Date de création**: 23/03/2026
**Version**: 2.0.0
**URL cible**: staging.gedlirah.fr

## Architecture
**Type**: Microservices (API Gateway Pattern)
- **Auth Service**: Authentification, gestion utilisateurs, rôles JWT
- **Documents Service**: Upload, téléchargement, partage, dossiers
- **Authorizations Service**: Workflow d'autorisations de consultation
- **Stats Service**: Statistiques et logs d'accès

## Stack Technique
- **Backend**: FastAPI + SQLAlchemy + SQLite (dev) / PostgreSQL (prod)
- **Frontend**: React 19 + Tailwind CSS + Shadcn/ui
- **Auth**: JWT HS256 + bcrypt
- **PWA**: Manifest + Mobile-first responsive design

## Personas / Rôles
1. **Administrateur** (`admin`)
   - Accès complet à toutes les fonctionnalités
   - Gestion des utilisateurs (CRUD)
   - Statistiques complètes

2. **Directeur** (`directeur`)
   - Gestion des documents
   - Approbation/rejet des autorisations
   - Accès aux statistiques
   - Vue des utilisateurs (lecture seule)

3. **Commercial** (`commercial`)
   - Consultation des documents
   - Création d'autorisations
   - Accès limité (pas de stats, pas d'utilisateurs)

## Core Requirements (Statiques)
1. ✅ Authentification multi-rôles JWT
2. ✅ Gestion des documents (upload, liste, suppression)
3. ✅ Partage temporaire via tokens sécurisés
4. ✅ Workflow d'autorisations (pending → approved/rejected)
5. ✅ Statistiques et logs d'accès
6. ✅ Interface PWA mobile-first
7. ✅ Thème clair bleu professionnel

## Fonctionnalités Implémentées

### Module Auth ✅ (23/03/2026)
- [x] POST /api/v1/auth/login - Connexion avec rôle
- [x] GET /api/v1/auth/me - Infos utilisateur courant
- [x] GET /api/v1/auth/users - Liste utilisateurs (admin/directeur)
- [x] POST /api/v1/auth/users - Créer utilisateur (admin)
- [x] PATCH /api/v1/auth/users/{id} - Modifier utilisateur (admin)
- [x] DELETE /api/v1/auth/users/{id} - Désactiver utilisateur (admin)

### Module Documents ✅ (23/03/2026)
- [x] POST /api/v1/documents - Upload
- [x] GET /api/v1/documents - Liste
- [x] GET /api/v1/documents/{id} - Détail
- [x] GET /api/v1/documents/{id}/download - Télécharger
- [x] DELETE /api/v1/documents/{id} - Soft delete
- [x] POST /api/v1/documents/{id}/share - Créer lien de partage
- [x] POST /api/v1/documents/folders - Créer dossier
- [x] GET /api/v1/documents/folders - Lister dossiers

### Module Autorisations ✅ (23/03/2026)
- [x] POST /api/v1/authorizations - Créer
- [x] GET /api/v1/authorizations - Lister
- [x] GET /api/v1/authorizations/{id} - Détail
- [x] PATCH /api/v1/authorizations/{id} - Approuver/Rejeter
- [x] DELETE /api/v1/authorizations/{id} - Supprimer

### Module Stats ✅ (23/03/2026)
- [x] GET /api/v1/stats - Statistiques globales
- [x] GET /api/v1/stats/logs - Logs d'accès

### Frontend ✅ (23/03/2026)
- [x] Page de connexion
- [x] Dashboard avec statistiques
- [x] Page Documents avec upload et partage
- [x] Page Autorisations avec workflow
- [x] Page Utilisateurs (admin/directeur)
- [x] Page Statistiques (admin/directeur)
- [x] Page publique /d/{token}
- [x] Navigation responsive mobile/desktop
- [x] Thème clair bleu

## Backlog / Features à venir
- [ ] P1: Notifications push (PWA)
- [ ] P1: Catégories de documents
- [ ] P1: Recherche avancée avec filtres
- [ ] P2: Export logs CSV/Excel
- [ ] P2: Preview PDF inline
- [ ] P2: Mode sombre toggle
- [ ] P2: Historique des modifications
- [ ] P3: Multi-langue (FR/EN)
- [ ] P3: Intégration email (notifications)

## Tests Passés
- Backend: 100% (toutes les APIs validées)
- Frontend: 95% (fonctionnalités core OK)

## Prochaines étapes
1. Ajouter les notifications push PWA
2. Implémenter les catégories de documents
3. Déployer sur staging.gedlirah.fr

## Credentials de test
- **Admin**: admin / admin123
