# CTFd-SAGE3 Plugin — Design Spec
**Date:** 2026-04-05
**Status:** Approved

---

## 1. Contexte et objectifs

Développer une intégration entre **CTFd** (plateforme CTF) et **SAGE-3** (mur collaboratif interactif) composée de deux éléments :

1. Un **plugin CTFd** (Python/Flask) qui pilote SAGE-3 via son API REST
2. Une **app plugin SAGE-3** (TypeScript/React) qui affiche le scoreboard live sur le mur

### Cas d'usage principaux

- **Visualisation d'événement** : scoreboard live sur un board SAGE global, visible par tous les spectateurs/organisateurs
- **Espace de travail collaboratif** : chaque équipe dispose d'un board SAGE dédié, automatiquement créé à l'inscription

### Scénarios couverts

| Événement CTFd | Action SAGE-3 |
|---|---|
| Équipe créée | Création automatique d'un board `[NomEquipe]` + app Scoreboard instanciée |
| Challenge résolu | Stickie de notification sur le board de l'équipe |
| En continu | Scoreboard live rafraîchi sur le board global et les boards d'équipes |

---

## 2. Architecture générale

```
┌─────────────────────┐         ┌──────────────────────────┐
│     CTFd Server     │         │      SAGE-3 Server       │
│  (Python/Flask)     │         │   (TypeScript/Node)      │
│                     │         │                          │
│  ┌───────────────┐  │  REST   │  ┌────────────────────┐  │
│  │  CTFd Plugin  │──┼────────►│  │   SAGE-3 REST API  │  │
│  │  (sage_wall)  │  │  JWT    │  │  /api/boards       │  │
│  └──────┬────────┘  │         │  │  /api/apps         │  │
│         │           │         │  └────────────────────┘  │
│  ┌──────▼────────┐  │         │                          │
│  │  API publique │◄─┼─────────┼──┐                       │
│  │  /api/sage/*  │  │  HTTPS  │  │  ┌─────────────────┐  │
│  └───────────────┘  │         │  └──│  SAGE Plugin App│  │
│                     │         │     │  (Scoreboard)   │  │
│  ┌───────────────┐  │         │     └─────────────────┘  │
│  │  CTFd DB      │  │         │                          │
│  │  SageTeamBoard│  │         └──────────────────────────┘
│  └───────────────┘  │
└─────────────────────┘
```

**Dépôt unique** : `CTFd-SAGE/` avec deux sous-répertoires `ctfd_plugin/` et `sage_app/`.

---

## 3. Composant 1 — Plugin CTFd

### Structure des fichiers

```
ctfd_plugin/
├── __init__.py          # load(app) — point d'entrée, enregistre tout
├── models.py            # SageTeamBoard : team_id → sage_board_id
├── events.py            # Listeners SQLAlchemy (team create, solve)
├── sage_client.py       # Client HTTP vers SAGE-3 API (auth JWT)
├── api.py               # Blueprint Flask : /api/sage/* (pour le plugin SAGE)
├── admin.py             # Blueprint admin CTFd : page de configuration
└── templates/
    └── admin/sage/
        └── config.html  # Page config admin CTFd
```

### Modèle de données

```python
class SageTeamBoard(db.Model):
    __tablename__ = 'sage_team_boards'
    team_id    = db.Column(db.Integer, db.ForeignKey('teams.id'), primary_key=True)
    board_id   = db.Column(db.String(64), nullable=True)    # NULL si création en échec
    room_id    = db.Column(db.String(64), nullable=True)
    status     = db.Column(db.String(16), default='pending')  # pending | ok | error
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    retry_at   = db.Column(db.DateTime, nullable=True)      # prochain essai si error
```

Configuration stockée dans `Configs` CTFd (clé/valeur) :

| Clé | Description |
|---|---|
| `sage_server_url` | URL base SAGE-3 (ex: `https://sage3.monlabo.fr`) |
| `sage_service_token` | JWT long-durée pour l'auth de service |
| `sage_api_key` | Clé statique `X-SAGE-Token` pour le plugin SAGE |
| `sage_global_board_id` | UUID du board scoreboard global |
| `sage_global_room_id` | UUID de la room SAGE parente |

### Événements et actions

**Création d'équipe** (`team.insert` SQLAlchemy event) :
1. Appel `POST /api/boards` → crée le board `[NomEquipe]`
2. Stocke `board_id` + `room_id` dans `SageTeamBoard`
3. Instancie une app `Scoreboard` (plugin SAGE) sur ce board
4. En cas d'échec : log + ajout en queue de retry (repassage toutes les 5 min)

**Challenge résolu** (`solve.insert` SQLAlchemy event) :
1. Récupère le `board_id` de l'équipe dans `SageTeamBoard`
2. Appel `POST /api/apps` → crée une `Stickie` colorée :
   ```
   ✓ [Nom du challenge] résolu par [Utilisateur] à [HH:MM]
   ```
3. En cas d'échec : log + queue de retry

**Retry queue** : thread background qui tourne toutes les 5 min, traite les opérations en échec.

### Endpoints API exposés

Tous sous le préfixe `/api/sage/`, méthode GET uniquement, auth par header `X-SAGE-Token`.

| Endpoint | Description |
|---|---|
| `GET /api/sage/scoreboard` | Classement complet (équipes, scores, solves) |
| `GET /api/sage/teams/:id/solves` | Liste des solves d'une équipe |
| `GET /api/sage/status` | Statut de la connexion SAGE-3 |

Rate limiting : max 1 requête / 5 secondes par IP sur `/api/sage/scoreboard`.

---

## 4. Composant 2 — SAGE Plugin App (Scoreboard)

### Structure des fichiers

```
sage_app/
├── package.json
├── tsconfig.json
├── vite.config.ts
└── src/
    ├── index.tsx              # Point d'entrée @sage3/sageplugin
    ├── App.tsx                # Composant principal — state SAGE partagé
    ├── components/
    │   ├── Scoreboard.tsx     # Tableau classement live
    │   └── TeamSolves.tsx     # Liste des solves d'une équipe (mode équipe)
    └── hooks/
        └── useCTFdData.ts     # Polling /api/sage/* + gestion d'erreurs
```

### État SAGE partagé

L'état SAGE garantit que tous les clients sur le mur voient la même vue simultanément :

```typescript
type ScoreboardState = {
  ctfd_url: string          // URL CTFd (ex: https://ctf.monlabo.fr)
  api_token: string         // Valeur du header X-SAGE-Token
  refresh_interval: number  // Intervalle de polling en secondes (défaut: 30)
  last_updated: string      // ISO timestamp du dernier fetch réussi
  mode: 'global' | 'team'  // Affichage global ou filtré par équipe
  team_id?: number          // Si mode='team', ID de l'équipe
}
```

### Comportement

- Poll `GET /api/sage/scoreboard` toutes les `refresh_interval` secondes
- Configurable via le panneau de propriétés SAGE natif (clic droit → settings)
- Si 3 polls consécutifs échouent : affiche un bandeau "Connexion CTFd indisponible"
- **Déploiement** : build → zip → upload une seule fois dans l'interface admin SAGE-3 ; instanciable sur n'importe quel board

---

## 5. Sécurité

| Flux | Mécanisme |
|---|---|
| CTFd → SAGE-3 API | Bearer JWT (token de service, stocké côté serveur uniquement) |
| SAGE App → CTFd API | Header `X-SAGE-Token` (clé statique read-only) |
| CORS | Origines autorisées = domaine SAGE-3 configuré en admin |
| Endpoints CTFd | GET uniquement, pas d'écriture possible depuis SAGE |

Le token JWT SAGE-3 ne transite jamais dans le HTML/JS client.

---

## 6. Gestion d'erreurs

| Situation | Comportement |
|---|---|
| SAGE-3 indisponible à la création d'équipe | Création CTFd continue, retry automatique toutes les 5 min |
| SAGE-3 indisponible au solve | Stickie mise en queue, retry automatique |
| CTFd indisponible côté SAGE App | Bandeau d'erreur après 3 échecs consécutifs |
| Équipe sans `board_id` (création ratée) | Action retry déclenchable manuellement depuis l'admin CTFd |

---

## 7. Hors scope

- Authentification Active Directory dans SAGE-3 (développement en cours séparément)
- Plugin LDAP/SSO pour CTFd
- Gestion des rooms SAGE-3 (une room existante est configurée en admin)
- Création de contenu de challenge sur les boards (énoncés, fichiers)

---

## 8. Structure du dépôt

```
CTFd-SAGE/
├── ctfd_plugin/        # Plugin Python/Flask
├── sage_app/           # Plugin SAGE TypeScript/React
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-04-05-ctfd-sage3-plugin-design.md
└── README.md
```
