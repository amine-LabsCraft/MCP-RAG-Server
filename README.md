<p align="center">
  <img src="./docs/images/accueil.svg" alt="MCP RAG Server : posez une question, Claude cherche chez vous. Dans une bibliothèque, un tiroir ou un livre s'éclaire selon la question." width="100%">
</p>

<div align="center">

# 📚 MCP RAG Server

**Vous posez une question en français. Claude ouvre le bon tiroir de votre base ou le bon passage de vos documents, puis vous répond en citant sa source.**

![Python](https://img.shields.io/badge/Python-3.11_|_3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-stdio-1C332D?style=for-the-badge)
![Claude Desktop](https://img.shields.io/badge/Claude-Desktop-D97757?style=for-the-badge&logo=claude&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-lecture_seule-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![FAISS](https://img.shields.io/badge/FAISS-index_local-2F6B59?style=for-the-badge)

[👋 Bienvenue](#-bienvenue-au-guichet) •
[🧭 Le trajet](#-le-trajet-dune-question) •
[🔎 La recherche](#-chercher-par-le-sens) •
[🔒 La sécurité](#-lire-oui-écrire-non) •
[💬 Essayer](#-à-vous-de-demander) •
[🚀 Installer](#-ouvrir-le-guichet) •
[🔧 En cas de panne](#-en-cas-de-panne)

</div>

---

## 👋 Bienvenue au guichet

Imaginez un bibliothécaire qui connaît vos chiffres et vos procédures. Ce serveur **MCP** joue ce rôle pour **Claude Desktop** : il lui ouvre une base SQLite et un dossier de documents, sans Docker et sans clé API.

| 🧰 3 | 🗄️ 4 | 📄 4 | 🔖 14 |
|:---:|:---:|:---:|:---:|
| outils pour Claude | tables de démo | documents de démo | passages indexés |

> [!NOTE]
> Votre base, vos documents et l'index restent sur votre ordinateur. Seuls les résultats utiles à la réponse sont transmis à Claude.

---

## 🧭 Le trajet d'une question

<p align="center">
  <img src="./docs/images/trajet.svg" alt="Trajet d'une question : Claude Desktop, serveur MCP, puis db_query, rag_search ou rag_get, et retour avec le résultat. Tout se passe sur votre ordinateur." width="100%">
</p>

**Ouvrez un outil pour voir ce qu'il sait faire.**

<details>
<summary><b>🗄️ <code>db_query</code></b>, celui qui compte · <code>mcp_server/db_tool.py</code></summary>

<br>

Claude écrit la requête SQL, l'outil l'exécute en lecture seule sur `data/app.db`.

| Reçoit | Renvoie |
|---|---|
| `sql`, et `params` si besoin | `columns`, `rows`, `row_count`, `elapsed_ms` |

</details>

<details>
<summary><b>🔎 <code>rag_search</code></b>, celui qui comprend · <code>mcp_server/rag_tools.py</code></summary>

<br>

Il trouve les passages dont le sens est proche de la question, même quand les mots sont différents.

| Reçoit | Renvoie, pour chaque passage |
|---|---|
| `query`, `top_k` de 1 à 20 (5 par défaut), `filters` par document ou par titre | `doc_id`, `chunk_id`, `title`, un extrait de 300 caractères au maximum et un `score` |

</details>

<details>
<summary><b>🔖 <code>rag_get</code></b>, celui qui cite · <code>mcp_server/rag_tools.py</code></summary>

<br>

Il rapporte le texte complet d'un passage, pour une citation exacte.

| Reçoit | Renvoie |
|---|---|
| `doc_id` et `chunk_id`, fournis par `rag_search` | `title` et `content` |

</details>

---

## 🔎 Chercher par le sens

Chaque passage devient un point. La question aussi. Il ne reste qu'à regarder **quels points sont ses voisins**.

<p align="center">
  <img src="./docs/images/recherche.svg" alt="La question « Quels délais de livraison pour l'Europe ? » se place parmi 14 passages. Les plus proches : Livraison passage 1 (0,57), Livraison passage 2 (0,37), Commerciale passage 1 (0,36)." width="100%">
</p>

Cette carte vient des vrais documents de démo, et les scores sont ceux du moteur. Seules les distances sont approximatives : 384 dimensions tiennent mal sur une image plate.

<details>
<summary><b>⚙️ Ce qui se passe en coulisses</b></summary>

<br>

1. **Découper** : chaque document est coupé en passages de 1 000 caractères environ, avec 150 caractères en commun, de préférence à la fin d'un paragraphe.
2. **Traduire en vecteurs** : le modèle `all-MiniLM-L6-v2` transforme chaque passage en 384 nombres, sur votre machine.
3. **Ranger** : les vecteurs vont dans un index FAISS, les textes dans une base SQLite, `meta.db`.
4. **Comparer** : la question suit le même chemin, puis FAISS classe les passages par similarité cosinus.

</details>

---

## 🔒 Lire oui, écrire non

Claude peut consulter votre base, jamais la modifier. Chaque requête passe **trois contrôles**.

<p align="center">
  <img src="./docs/images/securite.svg" alt="Trois contrôles protègent la base. SELECT passe. DELETE est refusé au premier contrôle. SELECT suivi de DROP TABLE est refusé au deuxième." width="100%">
</p>

<details>
<summary><b>🛂 Le détail des trois contrôles</b></summary>

<br>

| Contrôle | Règle |
|---|---|
| Premier mot | Seuls `SELECT`, `WITH`, `EXPLAIN` et `PRAGMA` sont acceptés |
| Mots interdits | 18 mots-clés sont bloqués partout dans la requête |
| Lecture seule | SQLite ouvre le fichier avec `mode=ro` |

Les 18 mots-clés : `INSERT`, `UPDATE`, `DELETE`, `DROP`, `CREATE`, `ALTER`, `REPLACE`, `TRUNCATE`, `ATTACH`, `DETACH`, `VACUUM`, `REINDEX`, `SAVEPOINT`, `ROLLBACK`, `COMMIT`, `BEGIN`, `GRANT`, `REVOKE`.

</details>

---

## 💬 À vous de demander

Copiez une question dans Claude Desktop, puis comparez avec la réponse attendue.

| Votre question | Outil | À retrouver dans la réponse |
|---|---|---|
| Quel est le chiffre d'affaires par catégorie, pour les commandes terminées ? | `db_query` | `Furniture` en tête, avec 3 543 |
| Quels sont les 3 meilleurs clients ? | `db_query` | Beta Industries, Acme Corp, Gamma LLC |
| Quels délais de livraison pour l'Europe ? | `rag_search` | 5 à 10 jours ouvrés |
| Quelle remise pour une commande de 6 000 € ? | `rag_search` | 10 % |
| Sous quel délai le support répond-il à un incident critique ? | `rag_search` | 1 heure |
| Cite le passage exact sur le droit de rétractation. | `rag_search` + `rag_get` | 14 jours calendaires |

Envie de corser le jeu ? Posez **deux questions en une** :

```text
Quel est le chiffre d'affaires de février 2025 par catégorie,
et quelle est la procédure pour accorder une remise exceptionnelle ?
```

D'autres idées vous attendent dans [`demo_questions.md`](./mcp-rag-server/mcp-rag-server/scripts/demo_questions.md).

---

## 🚀 Ouvrir le guichet

Il vous faut **Python 3.11 ou 3.12** et **Claude Desktop**, dans sa version hors Microsoft Store.

### 1. Récupérer le projet

```bash
git clone https://github.com/amine-LabsCraft/MCP-RAG-Server.git
cd MCP-RAG-Server/mcp-rag-server/mcp-rag-server
python -m venv .venv
```

| Système | Activer l'environnement |
|---|---|
| Windows PowerShell | `.venv\Scripts\Activate.ps1` |
| Windows CMD | `.venv\Scripts\activate.bat` |
| Linux ou macOS | `source .venv/bin/activate` |

```bash
pip install -e ".[dev]"
```

> [!NOTE]
> Sous Windows, choisissez un dossier dont le chemin ne contient pas d'accent. Sinon, FAISS ne peut pas ouvrir l'index.

### 2. Vérifier

Rien à configurer : la base et l'index de démo sont fournis, et le serveur les retrouve tout seul. Lancez simplement :

```bash
python scripts/test_tools.py
```

Au premier lancement, le modèle de recherche se télécharge (environ 80 Mo). Ensuite, plus besoin d'Internet pour chercher.

### 3. Présenter le serveur à Claude

Ouvrez le fichier de configuration de Claude Desktop :

| Système | Emplacement |
|---|---|
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |

Ajoutez-y le serveur, avec le chemin complet du Python de votre `.venv` :

```json
{
  "mcpServers": {
    "mcp-rag-server": {
      "command": "C:/chemin/vers/MCP-RAG-Server/mcp-rag-server/mcp-rag-server/.venv/Scripts/python.exe",
      "args": ["-m", "mcp_server"]
    }
  }
}
```

Sous macOS, le chemin se termine par `.venv/bin/python`. Redémarrez Claude Desktop : le guichet est ouvert. 🎉

---

## 📥 Ranger vos propres documents

1. Déposez vos fichiers `.txt` ou `.md` dans le dossier `docs/` du projet.
2. Quittez Claude Desktop, puis recréez l'index :

```bash
python scripts/ingest_docs.py --reset
```

3. Relancez Claude Desktop et posez votre question.

> [!TIP]
> Gardez l'option `--reset`. Sans elle, les documents de démo déjà indexés peuvent apparaître en double.

<details>
<summary><b>🎛️ Changer les réglages</b></summary>

<br>

Tout fonctionne sans réglage. Pour changer une valeur, créez un fichier `.env` à côté de `pyproject.toml`, écrivez une ligne par variable, par exemple `DOCS_DIR=mes_documents`, puis recréez l'index.

| Variable | Par défaut | Rôle |
|---|---|---|
| `DB_PATH` | `data/app.db` | Base SQLite à interroger |
| `DOCS_DIR` | `docs` | Dossier des documents à indexer |
| `INDEX_DIR` | `data/index` | Dossier où ranger l'index |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Modèle qui transforme les textes en vecteurs |
| `CHUNK_SIZE` | `1000` | Taille d'un passage, en caractères |
| `CHUNK_OVERLAP` | `150` | Partie commune entre deux passages |
| `LOG_LEVEL` | `INFO` | Niveau de détail du journal |

Un chemin relatif part toujours du dossier du projet. Un chemin complet est gardé tel quel.

Vous préférez OpenAI ? Installez le paquet `openai`, puis indiquez `EMBEDDING_MODEL=openai` et `OPENAI_API_KEY`. Dans ce cas, le texte de vos documents est envoyé à OpenAI.

</details>

---

## 🗂️ Visiter les rayons

<details>
<summary><b>🗄️ La base de démo</b> · <code>data/app.db</code></summary>

<br>

| Table | Lignes | Contenu |
|---|:---:|---|
| `products` | 10 | Produits de 5 catégories |
| `customers` | 8 | Clients B2B et B2C, dans 5 pays |
| `orders` | 15 | Commandes de décembre 2024 à mars 2025 |
| `order_items` | 26 | Lignes de commande, avec quantité et prix |

Pour la recréer : `python scripts/setup_db.py`.

</details>

<details>
<summary><b>📄 Les documents de démo</b> · <code>docs/</code></summary>

<br>

| Fichier | Vous y trouverez |
|---|---|
| `politique_commerciale.md` | Tarifs, remises de 5 à 15 %, remise fidélité |
| `politique_retours.md` | Rétractation, produits défectueux, règles B2B |
| `onboarding_client.md` | Accueil d'un client, engagements du support |
| `livraison_sla.txt` | Délais, transporteurs, réclamations |

</details>

<details>
<summary><b>📁 La structure du projet</b></summary>

<br>

```text
MCP-RAG-Server/
├── docs/images/              # Visuels animés de ce README
└── mcp-rag-server/mcp-rag-server/
    ├── mcp_server/
    │   ├── __main__.py       # Point d'entrée du serveur
    │   ├── db_tool.py        # db_query et ses contrôles
    │   └── rag_tools.py      # rag_search et rag_get
    ├── rag/
    │   ├── config.py         # Réglages lus dans .env
    │   ├── chunker.py        # Découpage des documents
    │   ├── embedder.py       # Passage du texte aux vecteurs
    │   ├── store.py          # Index FAISS et textes
    │   └── retriever.py      # Recherche
    ├── scripts/              # Base de démo, indexation, vérification
    ├── docs/                 # Documents à indexer
    ├── data/                 # Base SQLite et index
    └── tests/                # Tests pytest
```

</details>

<details>
<summary><b>🧪 Les tests</b></summary>

<br>

```bash
pytest tests/ -v
```

50 tests couvrent le découpage des documents, l'index, les chemins et les contrôles SQL.

</details>

---

## 🔧 En cas de panne

<details>
<summary><b>Claude ne voit pas les outils</b></summary>

<br>

- Le chemin de `command` est-il complet, et pointe-t-il vers le Python du `.venv` ?
- Le fichier JSON est-il valide ? Une virgule de trop suffit à le bloquer.
- Avez-vous complètement quitté Claude Desktop avant de le relancer ?

</details>

<details>
<summary><b>« Database not found »</b></summary>

<br>

- **Base de démo** : recréez-la avec `python scripts/setup_db.py`.
- **Votre propre base** : vérifiez `DB_PATH` dans votre fichier `.env`. Ne lancez pas `setup_db.py`, qui y ajouterait les tables de démo.

</details>

<details>
<summary><b>La recherche ne trouve rien, ou répète le même passage</b></summary>

<br>

- L'index n'est plus aligné avec les documents : recréez-le avec `python scripts/ingest_docs.py --reset`.
- Sous Windows, vérifiez que le chemin du projet ne contient pas d'accent.

</details>

<details>
<summary><b>Le serveur met du temps à démarrer</b></summary>

<br>

C'est normal : le modèle de recherche se charge au démarrage, ce qui peut prendre une quinzaine de secondes. Ensuite, les recherches sont presque immédiates.

Si le démarrage échoue la toute première fois, lancez `python scripts/test_tools.py` pour télécharger le modèle, puis relancez Claude Desktop.

</details>

---

## 🏷️ Fiche de prêt : auteur et licence

<p align="center">
  <a href="https://amine-aitali-5752.netlify.app/"><img src="./docs/images/fiche_de_pret.svg" alt="Fiche de prêt de MCP RAG Server. Auteur : Amine Ait Ali. Emprunteur : vous. Retour prévu : jamais. Tampon : licence MIT, emprunt libre." width="100%"></a>
</p>

| 📇 Votre emprunt | |
|---|---|
| ✍️ **Auteur** | Amine Ait Ali : [GitHub](https://github.com/amine-LabsCraft), [portfolio](https://amine-aitali-5752.netlify.app/) |
| 📜 **Conditions** | Projet sous [licence MIT](https://github.com/amine-LabsCraft/telecom-fraud-detection/blob/main/LICENSE) |
| 📅 **Retour prévu** | Jamais, gardez-le et adaptez-le |
| ⭐ **Amende de retard** | Aucune, mais une étoile sur GitHub fait toujours plaisir |
