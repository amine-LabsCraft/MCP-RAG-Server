# MCP RAG Server

A local **Model Context Protocol (MCP)** server exposing three tools to Claude Desktop / Claude Code:

| Tool | Description |
|---|---|
| `db_query` | Read-only SQL against a local SQLite database |
| `rag_search` | Semantic search over internal documents (.txt / .md) |
| `rag_get` | Retrieve a full passage by exact identifiers (for citations) |

Your database, documents and index **stay on your computer**; only the results needed for the answer are sent to Claude. Embeddings use [sentence-transformers](https://www.sbert.net/), the vector index is [FAISS](https://github.com/facebookresearch/faiss), and the database is SQLite.

---

## Repository layout

```
mcp-rag-server/
├── mcp_server/
│   ├── __init__.py
│   ├── __main__.py      # MCP server entry-point (stdio transport)
│   ├── db_tool.py       # db_query implementation + SQL security
│   └── rag_tools.py     # rag_search + rag_get wrappers
├── rag/
│   ├── __init__.py
│   ├── config.py        # Pydantic settings (loaded from .env)
│   ├── chunker.py       # .txt / .md → overlapping chunks
│   ├── embedder.py      # Local (sentence-transformers) or OpenAI embeddings
│   ├── store.py         # FAISS index + SQLite metadata
│   └── retriever.py     # High-level RAG API (lazy singletons)
├── docs/                # Source documents to index (add your own here)
│   ├── politique_commerciale.md
│   ├── politique_retours.md
│   ├── onboarding_client.md
│   └── livraison_sla.txt
├── data/                # Auto-created at runtime
│   ├── app.db           # Demo SQLite database
│   └── index/           # FAISS index + metadata
├── scripts/
│   ├── setup_db.py      # Create & populate the demo database
│   ├── ingest_docs.py   # Parse docs/ → embed → store in FAISS
│   ├── test_tools.py    # End-to-end tool smoke-tests
│   └── demo_questions.md # 10 prompts to try in Claude Desktop
├── tests/               # pytest unit tests
│   ├── test_db_tool.py
│   ├── test_chunker.py
│   ├── test_config.py
│   └── test_store.py
├── pyproject.toml
└── README.md
```

---

## How to run (6 steps)

### Step 1 – Clone and enter the project

```bash
git clone <your-repo-url> mcp-rag-server
cd mcp-rag-server
```

### Step 2 – Create virtual environment and install dependencies

```bash
python3.11 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -e ".[dev]"
```

> **First run note:** `sentence-transformers` will download the embedding model (~80 MB for `all-MiniLM-L6-v2`) on first use and cache it in `~/.cache/torch/sentence_transformers`.

### Step 3 – Configure (optional)

Nothing to do: the project finds its own folders.

To change a path, the model or the log level, create a `.env` file next to `pyproject.toml` (see [Configuration reference](#configuration-reference-env)).

### Step 4 – Create the demo database

```bash
python scripts/setup_db.py
```

Output example:
```
09:00:01 [INFO] root – Table products         → 10 rows
09:00:01 [INFO] root – Table customers        → 8 rows
09:00:01 [INFO] root – Table orders           → 15 rows
09:00:01 [INFO] root – Table order_items      → 26 rows
09:00:01 [INFO] root – Demo database created at data/app.db
```

### Step 5 – Index the documents

```bash
python scripts/ingest_docs.py --reset
```

Output example:
```
09:00:05 [INFO] rag.chunker – Parsed 4 files → 14 chunks total
09:00:07 [INFO] rag.store – Added 14 new chunks to the store.

✅  Ingested 14 chunks  |  Index total: 14 chunks
```

`--reset` rebuilds the index from scratch. Without it, only new passages are added, and a modified document keeps its old text.

### Step 6 – Connect Claude Desktop

Add this server to your Claude Desktop config file:

**macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`  
**Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "mcp-rag-server": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["-m", "mcp_server"],
      "cwd": "/absolute/path/to/mcp-rag-server"
    }
  }
}
```

Restart Claude Desktop. The three tools (`db_query`, `rag_search`, `rag_get`) should appear in the tool picker.

---

## Verification commands

### Run unit tests
```bash
pytest tests/ -v
```

### Smoke-test all three tools directly (no MCP transport needed)
```bash
python scripts/test_tools.py
```

### Start the MCP server manually (to check it launches without error)
```bash
python -m mcp_server
# → Outputs: "MCP server ready – waiting for messages."
# Press Ctrl+C to stop.
```

---

## Demo

Open `scripts/demo_questions.md` for 10 ready-to-use prompts.

Example combined prompt:
> *"Quel est le CA réalisé en février 2025 par catégorie de produit ? Et quelle est la procédure interne pour accorder une remise commerciale ?"*

Expected behaviour:
1. Claude calls `db_query` with a SQL aggregation on `order_items + orders`.
2. Claude calls `rag_search` with query *"procédure remise commerciale"*.
3. Claude calls `rag_get` to retrieve the exact passage and cites `doc_id` + `chunk_id`.

---

## LLM behaviour rules (include in your system prompt)

```
- For any numerical / data question → use db_query.
- For any procedure / definition / policy question → use rag_search, then cite doc_id + chunk_id.
- If rag_search returns no results → say so explicitly and ask the user for clarification.
- NEVER attempt INSERT / UPDATE / DELETE – the tool will refuse and return an error.
- Always include the doc_id and chunk_id in your answer when citing RAG results.
```

---

## Tool reference

### `db_query`

```json
{
  "sql": "SELECT ...",
  "params": null
}
```

Returns:
```json
{
  "columns": ["col1", "col2"],
  "rows": [[1, "value"], ...],
  "row_count": 42,
  "elapsed_ms": 1.23
}
```

**Security:** only `SELECT`, `WITH`, `EXPLAIN`, `PRAGMA` are allowed. Any statement containing `INSERT`, `UPDATE`, `DELETE`, `DROP`, `CREATE`, `ALTER`, `REPLACE`, `TRUNCATE`, `ATTACH`, `DETACH`, `VACUUM`, `REINDEX`, `SAVEPOINT`, `ROLLBACK`, `COMMIT`, `BEGIN`, `GRANT`, or `REVOKE` is rejected with a `ValueError`.

### `rag_search`

```json
{
  "query": "procédure remise commerciale",
  "top_k": 5,
  "filters": {"title": "politique"}
}
```

Returns:
```json
[
  {
    "doc_id": "a3f1...",
    "title": "Politique Commerciale",
    "chunk_id": "b2e9...",
    "excerpt": "Pour toute remise dépassant les barèmes standards…",
    "score": 0.87
  }
]
```

### `rag_get`

```json
{
  "doc_id": "a3f1...",
  "chunk_id": "b2e9..."
}
```

Returns:
```json
{
  "doc_id": "a3f1...",
  "chunk_id": "b2e9...",
  "title": "Politique Commerciale",
  "content": "Pour toute remise dépassant les barèmes standards, le commercial doit : …"
}
```

---

## Configuration reference (`.env`)

| Variable | Default | Description |
|---|---|---|
| `DB_PATH` | `data/app.db` | SQLite database path |
| `DOCS_DIR` | `docs` | Folder with .txt/.md files to index |
| `INDEX_DIR` | `data/index` | FAISS index + metadata storage |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | HuggingFace model name, or `openai` |
| `CHUNK_SIZE` | `1000` | Target chunk size in characters |
| `CHUNK_OVERLAP` | `150` | Overlap between consecutive chunks |
| `LOG_LEVEL` | `INFO` | Python logging level |
| `OPENAI_API_KEY` | *(unset)* | Required only if `EMBEDDING_MODEL=openai` |

Relative paths start at the project folder. Absolute paths are kept as they are.

### Using OpenAI embeddings (fallback)

1. Set `EMBEDDING_MODEL=openai` in `.env`.
2. Set `OPENAI_API_KEY=sk-...` in `.env`.
3. Optionally set `OPENAI_EMBEDDING_MODEL=text-embedding-3-small`.
4. Re-run `python scripts/ingest_docs.py --reset`.

---

## Adding your own documents

1. Drop `.txt` or `.md` files into `docs/`.
2. Run `python scripts/ingest_docs.py --reset`.
3. Restart Claude Desktop (or the MCP server process).

---

## Demo database schema

```sql
products   (id, name, category, unit_price)
customers  (id, name, country, segment)          -- segment: 'B2B' | 'B2C'
orders     (id, customer_id, order_date, status) -- status: 'completed'|'pending'|'cancelled'
order_items(id, order_id, product_id, quantity, unit_price)
```

Sample queries:
```sql
-- Revenue by category (completed orders)
SELECT p.category, SUM(oi.quantity * oi.unit_price) AS revenue
FROM order_items oi
JOIN products p ON p.id = oi.product_id
JOIN orders o ON o.id = oi.order_id
WHERE o.status = 'completed'
GROUP BY p.category
ORDER BY revenue DESC;

-- Top 3 B2B customers
SELECT c.name, SUM(oi.quantity * oi.unit_price) AS revenue
FROM order_items oi
JOIN orders o ON o.id = oi.order_id
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'completed' AND c.segment = 'B2B'
GROUP BY c.id
ORDER BY revenue DESC
LIMIT 3;
```

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `ModuleNotFoundError: mcp` | Run `pip install -e ".[dev]"` inside the venv |
| `FileNotFoundError: data/app.db` | Run `python scripts/setup_db.py` |
| `rag_search returns []` | Run `python scripts/ingest_docs.py --reset` |
| Index cannot be opened on Windows | Move the project to a folder whose path has no accented characters |
| Model download hangs | Check your internet connection (first run only) |
| `python -m mcp_server` crashes | Check logs; ensure `.env` paths exist |
| Claude Desktop doesn't see tools | Verify `cwd` and `command` paths in `claude_desktop_config.json` are absolute |
| Wrong Python version | Ensure `python --version` shows 3.11+ |

---

## Acceptance criteria checklist

- [x] `python -m mcp_server` starts without error
- [x] `python scripts/ingest_docs.py` indexes docs/ and prints chunk count
- [x] `python scripts/test_tools.py` executes 1 `db_query` + 1 `rag_search` + 1 `rag_get` and shows results
- [x] All tools return JSON-serialisable dicts / lists
- [x] `db_query` refuses INSERT / UPDATE / DELETE / DDL (tested in `tests/test_db_tool.py`)
- [x] `rag_search` results include `doc_id`, `chunk_id`, `title`, `excerpt` (≤300 chars)
- [x] `rag_get` raises `KeyError` for unknown identifiers
- [x] Unit tests: `pytest tests/ -v` passes
