# 🚀 GUIDE DE DÉMARRAGE — MCP RAG Server

## C'est quoi ce projet ?

Un serveur MCP local qui donne à **Claude Desktop** accès à 3 outils :

- 🗄️ **`db_query`** — interroger une base SQLite en lecture seule (SQL)
- 🔍 **`rag_search`** — chercher dans vos documents internes (.txt / .md)
- 📄 **`rag_get`** — récupérer un passage exact pour citation

Votre base, vos documents et l'index restent **sur votre ordinateur**, sans Docker. Seuls les résultats utiles à la réponse sont transmis à Claude.

---

## ✅ Prérequis

- Python **3.11 ou supérieur** → vérifier : `python3 --version`
- Claude Desktop installé
- Connexion internet pour le **premier lancement uniquement** (téléchargement du modèle d'embedding ~80 Mo)

---

## 📦 Installation — 6 étapes

### Étape 1 — Extraire le zip

Extraire le contenu du zip dans un dossier, par exemple :
- **macOS/Linux** : `~/mcp-rag-server/`
- **Windows** : `C:\Users\VotreNom\mcp-rag-server\`

Ouvrir un terminal dans ce dossier.

---

### Étape 2 — Créer l'environnement virtuel Python

**macOS / Linux :**
```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell) :**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Le prompt doit afficher `(.venv)` devant.

---

### Étape 3 — Installer les dépendances

```bash
pip install -e ".[dev]"
```

> ⏳ Cette étape prend 2-5 minutes (télécharge sentence-transformers, faiss, mcp…)

---

### Étape 4 — Configurer (facultatif)

Rien à faire : le projet retrouve ses dossiers tout seul.

Pour changer un chemin ou le modèle d'embedding, créer un fichier `.env` à côté de `pyproject.toml`, avec une ligne par réglage :

```env
DOCS_DIR=mes_documents
```

---

### Étape 5 — Créer la base de données de démo + indexer les documents

```bash
# Crée data/app.db avec des données de vente (produits, clients, commandes)
python scripts/setup_db.py

# Indexe les documents dans docs/ (première fois : télécharge le modèle ~80 Mo)
python scripts/ingest_docs.py --reset
```

Résultat attendu pour `ingest_docs.py` :
```
✅  Ingested 14 chunks  |  Index total: 14 chunks
```

---

### Étape 6 — Connecter Claude Desktop

Ouvrir le fichier de configuration de Claude Desktop :

- **macOS** : `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows** : `%APPDATA%\Claude\claude_desktop_config.json`

Ajouter (en remplaçant les chemins par vos chemins **absolus**) :

**macOS / Linux :**
```json
{
  "mcpServers": {
    "mcp-rag-server": {
      "command": "/Users/VOTRE_NOM/mcp-rag-server/.venv/bin/python",
      "args": ["-m", "mcp_server"],
      "cwd": "/Users/VOTRE_NOM/mcp-rag-server"
    }
  }
}
```

**Windows :**
```json
{
  "mcpServers": {
    "mcp-rag-server": {
      "command": "C:\\Users\\VOTRE_NOM\\mcp-rag-server\\.venv\\Scripts\\python.exe",
      "args": ["-m", "mcp_server"],
      "cwd": "C:\\Users\\VOTRE_NOM\\mcp-rag-server"
    }
  }
}
```

**Redémarrer Claude Desktop.** Les outils apparaissent dans la barre d'outils.

---

## 🧪 Vérification que tout fonctionne

```bash
# Test 1 : le serveur démarre sans erreur (Ctrl+C pour arrêter)
python -m mcp_server

# Test 2 : smoke-test des 3 outils
python scripts/test_tools.py

# Test 3 : tests unitaires
pytest tests/ -v
```

---

## 💬 Exemples de prompts à tester dans Claude Desktop

Une fois connecté, essayez ces questions :

```
Quel est le chiffre d'affaires total par catégorie de produit ?
```
→ Déclenche `db_query`

```
Quelle est la procédure pour accorder une remise commerciale exceptionnelle ?
```
→ Déclenche `rag_search` + `rag_get`

```
Quel est le CA de février 2025 par produit, et quelle est la politique de retours ?
```
→ Déclenche `db_query` + `rag_search` + `rag_get` (question combinée)

Voir `scripts/demo_questions.md` pour 10 prompts complets.

---

## 📁 Ajouter vos propres documents

1. Copier vos fichiers `.txt` ou `.md` dans le dossier `docs/`
2. Relancer l'indexation :
   ```bash
   python scripts/ingest_docs.py --reset
   ```
3. Redémarrer Claude Desktop

---

## 🗄️ Structure de la base de données de démo

```
products    → 10 produits (Electronics, Furniture, Software…)
customers   →  8 clients (B2B et B2C, France/Allemagne/USA…)
orders      → 15 commandes (déc. 2024 → mars 2025)
order_items → 26 lignes de commande
```

---

## 🔧 Problèmes fréquents

| Symptôme | Solution |
|---|---|
| `ModuleNotFoundError` | Vérifier que le venv est activé : `source .venv/bin/activate` |
| `FileNotFoundError: data/app.db` | Relancer `python scripts/setup_db.py` |
| `rag_search` renvoie `[]` | Relancer `python scripts/ingest_docs.py --reset` |
| L'index ne s'ouvre pas sous Windows | Déplacer le projet dans un dossier dont le chemin ne contient pas d'accent |
| Claude Desktop ne voit pas les outils | Vérifier les chemins **absolus** dans `claude_desktop_config.json` et redémarrer |
| Erreur au premier `ingest_docs.py` | Connexion internet requise pour télécharger le modèle (~80 Mo, une seule fois) |
| `python --version` < 3.11 | Installer Python 3.11+ depuis python.org |

---

## 📐 Architecture résumée

```
Claude Desktop
    │  (stdio)
    ▼
mcp_server/__main__.py   ← point d'entrée MCP
    ├── db_tool.py        ← SQL read-only → data/app.db
    └── rag_tools.py      ← rag_search / rag_get
            │
            ▼
        rag/retriever.py
            ├── embedder.py   (sentence-transformers, local)
            └── store.py      (FAISS index + SQLite metadata)
                    │
                    └── data/index/   ← index vectoriel persistant
```
