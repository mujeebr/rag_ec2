# RAG Workshop — Instructor Guide

Use this document to teach the full project end-to-end. Follow the steps **in order**. Each step explains **what to do**, **why you do it**, and **which files to copy** from the reference repo (`rag_workshop/`) into your teaching copy.

**Reference repo (solution):** `/Users/mac/Downloads/rag_workshop`  
**Region in examples:** `ap-south-1` (Mumbai) — use one region everywhere.

---

## What candidates will build

A production-style RAG system:

| Piece | Technology | Role |
|-------|------------|------|
| Document conversion | Docling | PDF/DOCX/HTML → Markdown |
| File storage | **S3** | Raw files + cleaned Markdown |
| Document registry | **DynamoDB** | `doc_id`, title, hash, chunk count |
| Vector search | **Chroma** (on EC2) | Embeddings for semantic search |
| Keyword search | **BM25** (in app) | Lexical search over same corpus |
| Fusion | RRF | Combines dense + BM25 rankings |
| Reranking | Top-K / optional LLM | Picks best chunks for the prompt |
| Answers | **GPT-4o** (OpenAI) | Grounded answers from context |
| Orchestration | **LangGraph** | load history → retrieve → rerank → answer → save history |
| Chat UI | **Streamlit** | Browser chat |
| Chat memory | **ElastiCache Redis** | Per-session message history |
| Hosting | **EC2 + Docker Compose** | Chroma, app, nginx on one server |

```mermaid
flowchart LR
    subgraph ingest [Ingestion]
        Docs[PDF / DOCX] --> Docling[Docling]
        Docling --> S3[(S3)]
        Docling --> Chunks[Chunk + Embed]
        Chunks --> Chroma[(Chroma)]
        Chunks --> DDB[(DynamoDB)]
    end

    subgraph query [Query]
        User[User] --> UI[Streamlit]
        UI --> Agent[LangGraph]
        Agent --> Chroma
        Agent --> BM25[BM25]
        Agent --> GPT[GPT-4o]
        Agent <--> Redis[(Redis)]
    end
```

---

## Part 0 — Before the workshop

### What you need

- AWS account (IAM user, not root, for daily use)
- OpenAI API key with billing enabled
- Laptop with Python 3.11+ (3.14 works if dependencies install)
- SSH key pair for EC2
- Sample documents (e.g. a PDF CV in a `mydocs/` folder)

### Teaching approach

1. **Session A (local):** Build folders, copy code in layers, run ingestion locally (S3 optional at first).
2. **Session B (AWS):** Create S3, DynamoDB, Redis, EC2; deploy with Docker.
3. **Session C (live demo):** Ingest on EC2, chat in browser, show S3/DynamoDB/Redis.

Candidates should type or paste along — not only watch.

---

## Part 1 — Create a fresh teaching folder

**Why:** Keeps the reference solution intact while candidates build their own copy.

### Step 1.1 — Create the root folder

On your Mac:

```bash
mkdir -p ~/teach/rag_workshop_live
cd ~/teach/rag_workshop_live
```

**Why:** A separate tree avoids overwriting the reference repo and lets you reset between cohorts.

### Step 1.2 — Create the same folder structure (empty)

Run once:

```bash
mkdir -p app
mkdir -p rag/domain rag/ingestion rag/retrieval rag/agent rag/storage
mkdir -p scripts tests infra/nginx mydocs
touch rag/__init__.py rag/domain/__init__.py rag/ingestion/__init__.py
touch rag/retrieval/__init__.py rag/agent/__init__.py rag/storage/__init__.py
touch app/__init__.py
```

**Why:** Mirrors the final layout so imports (`from rag.config import ...`) work from day one.

### Target layout (what you are building toward)

```text
rag_workshop_live/
├── app/
│   └── main.py                 # Streamlit UI
├── rag/
│   ├── config.py               # Settings from .env
│   ├── domain/
│   │   ├── models.py           # Ingestion models
│   │   └── query_models.py     # Chat + retrieval models
│   ├── ingestion/              # Docling → S3 → chunk → embed → Chroma
│   ├── retrieval/              # Dense + BM25 + hybrid + rerank
│   ├── agent/                  # LangGraph RAG agent
│   └── storage/                # S3, DynamoDB, Chroma, Redis, local fallbacks
├── scripts/
│   └── ingest.py               # CLI for ingestion
├── tests/
├── infra/
│   ├── docker-compose.yml
│   ├── Dockerfile.app
│   ├── Dockerfile.ingest
│   ├── env.ec2.example
│   └── nginx/nginx.conf
├── mydocs/                     # Sample PDFs for class
├── requirements.txt            # Full (includes Docling)
├── requirements-app.txt        # Slim (EC2 app only)
├── .env.example
└── .env                        # Secrets (never commit)
```

### Step 1.3 — How to copy files while teaching

From the **reference** repo, copy into `~/teach/rag_workshop_live/`:

```bash
REF=/Users/mac/Downloads/rag_workshop
DEST=~/teach/rag_workshop_live

# Example: copy one file
cp "$REF/rag/config.py" "$DEST/rag/config.py"

# Example: copy a whole package
cp -r "$REF/rag/ingestion/"* "$DEST/rag/ingestion/"
```

**Teaching tip:** Copy **one layer at a time** (see Part 3), run a quick test, then continue.

---

## Part 2 — Understand the architecture (5-minute whiteboard)

Explain this flow before writing code:

### Ingestion pipeline (run once per document set)

1. **Discover files** in a folder (`file_discovery.py`).
2. **Convert** with Docling to Markdown (`converter.py`).
3. **Clean** Markdown (`cleaner.py`).
4. **Upload** raw + markdown to **S3** (`s3_store.py`).
5. **Load** text + metadata (`loader.py`).
6. **Chunk** text (`chunker.py`).
7. **Embed** with OpenAI (`embedder.py`).
8. **Upsert** vectors into **Chroma** (`chroma_store.py`).
9. **Save** doc metadata in **DynamoDB** (`dynamodb_store.py`).

**Why S3 + DynamoDB + Chroma?**

- **S3** — durable file store; re-ingest without re-uploading from laptop.
- **DynamoDB** — fast lookup of which docs exist and their hash (skip re-embed if unchanged).
- **Chroma** — vector similarity search (the “semantic” part of RAG).

### Query pipeline (every user message)

1. **Load chat history** from **Redis** (or local JSON if Redis empty).
2. **Retrieve** top chunks: Chroma (dense) + BM25 (lexical) → **RRF fusion**.
3. **Rerank** to top 5 chunks.
4. **Call GPT-4o** with context + history.
5. **Save** user + assistant messages to Redis.

**Why hybrid retrieval?**  
Semantic search misses exact keywords (names, IDs); BM25 misses paraphrases. Together they are more robust.

**Why Redis?**  
Streamlit sessions are stateless; Redis stores conversation per `session_id` across requests.

**Why EC2?**  
One machine runs Chroma + app + nginx; AWS managed services handle files, metadata, and chat memory.

---

## Part 3 — Build the code (teaching order)

Follow this order in class. After each block, say **why** (column below).

| Order | Copy from reference | Why this layer exists |
|-------|---------------------|------------------------|
| 1 | `.env.example`, `rag/config.py` | Single place for API keys and service URLs |
| 2 | `rag/domain/models.py`, `query_models.py` | Shared data shapes (documents, chunks, messages) |
| 3 | `rag/storage/protocols.py`, `chat_protocols.py` | Interfaces so you can swap S3 vs local without changing pipeline |
| 4 | `s3_store.py`, `dynamodb_store.py`, `local_store.py`, `local_metadata_store.py` | Cloud + local fallbacks for dev without AWS |
| 5 | `chroma_client.py`, `chroma_store.py` | Vector DB access |
| 6 | `redis_chat_store.py`, `local_chat_store.py`, `storage/factory.py` | Wire stores from settings |
| 7 | `rag/ingestion/protocols.py` + converter, cleaner, loader, chunker, embedder, hashing, file_discovery | Pluggable ingestion steps |
| 8 | `rag/ingestion/pipeline.py`, `factory.py` | Orchestrates ingestion (SOLID: depend on protocols) |
| 9 | `scripts/ingest.py` | CLI entry for batch ingest |
| 10 | `rag/retrieval/protocols.py`, dense, bm25, rrf, hybrid, reranker, factory | Query-time search |
| 11 | `rag/agent/state.py`, `prompts.py`, `graph.py`, `factory.py` | LangGraph workflow |
| 12 | `app/main.py` | Streamlit chat UI |
| 13 | `requirements.txt`, `requirements-app.txt` | Dependencies |
| 14 | `infra/*`, `tests/*` | Docker + tests |

### Step 3.1 — Config and environment

```bash
cp "$REF/.env.example" "$DEST/.env.example"
cp "$REF/rag/config.py" "$DEST/rag/config.py"
```

Create `$DEST/.env` from `.env.example` and set `OPENAI_API_KEY`.

**Why:** Pydantic Settings loads env once; same code works on laptop and EC2.

### Step 3.2 — Local virtualenv (laptop only)

```bash
cd ~/teach/rag_workshop_live
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Why:** Docling and dev tools are heavy; EC2 app image uses `requirements-app.txt` without Docling to save disk.

### Step 3.3 — Test ingestion locally (optional before AWS)

```bash
# Leave S3_BUCKET empty in .env → uses local data/ folder
python scripts/ingest.py --path ./mydocs --force
```

**Why:** Proves the pipeline before paying for EC2. Logs should show `local_store` first, then `s3_store` after AWS is configured.

### Step 3.4 — Important: Chroma version pin

In `requirements-app.txt` and `requirements.txt` use:

```text
chromadb==0.6.3
```

**Why:** Docker runs `chromadb/chroma:0.6.3`. A newer Python client (e.g. 1.5.x) against that server causes chat error: `KeyError('_type')`. Client and server versions must match.

### Step 3.5 — Redis TLS on EC2

ElastiCache often requires `rediss://` (TLS). The reference `redis_chat_store.py` sets `ssl_cert_reqs` for `rediss://` URLs.

**Why:** Without TLS settings, Redis connection fails even when security groups are correct.

---

## Part 4 — AWS setup (console, in order)

Do these **before** launching EC2. Replace bucket/account names with yours.

| Step | What to create | Why |
|------|----------------|-----|
| 4.1 | IAM user `rag-dev` (programmatic access) | CLI from laptop (`aws s3 ls`, etc.) |
| 4.2 | S3 bucket e.g. `my-rag-bucket-2026` | Store raw + markdown files |
| 4.3 | DynamoDB table `rag-doc-metadata`, PK `doc_id` (String), on-demand | Track ingested documents |
| 4.4 | Security group `rag-ec2-sg`: SSH 22 (My IP), HTTP 80 (0.0.0.0/0) | SSH for you; public web UI |
| 4.5 | Security group `rag-redis-sg`: TCP 6379 from `rag-ec2-sg` | Redis not on public internet |
| 4.6 | ElastiCache Redis `rag-redis`, `cache.t3.micro`, attach `rag-redis-sg` | Chat history across requests |
| 4.7 | IAM policy `rag-ec2-policy` (S3 + DynamoDB + optional SSM) | EC2 app reads/writes AWS without hard-coded keys |
| 4.8 | IAM role `rag-ec2-role` for EC2 + attach policy | Instance credentials via role |
| 4.9 | (Optional) SSM parameters `/rag/openai-api-key`, `/rag/redis-url`, etc. | Secrets not in git |
| 4.10 | EC2 `t3.large`, Amazon Linux 2023, `rag-ec2-sg`, instance profile `rag-ec2-role`, 30+ GiB disk | Enough RAM/CPU for Docker builds |

**Instructor note — HTTP rule:** Allow port 80 for **IPv4** (`0.0.0.0/0`), not only IPv6, or the browser will not load.

**Instructor note — Redis URL:** If cluster uses TLS, use:

```text
rediss://your-endpoint.cache.amazonaws.com:6379/0
```

---

## Part 5 — Deploy on EC2 (follow as-is)

### Step 5.1 — Launch and connect

1. Launch EC2 (Step 4.10). Copy **public IP**.
2. Connect:

```bash
chmod 400 /path/to/your-key.pem
ssh -i /path/to/your-key.pem ec2-user@YOUR_EC2_PUBLIC_IP
```

**Why:** All Docker commands below run on the server.

### Step 5.2 — Install Docker on EC2

```bash
sudo dnf update -y
sudo dnf install -y docker git
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user
exit
```

SSH in again, then install Compose plugin:

```bash
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -SL "https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-$(uname -m)" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
docker compose version
```

**Why:** Compose runs Chroma + Streamlit + nginx as one stack.

### Step 5.3 — Copy project to EC2 (from your Mac)

**Do not copy `.venv` or `data/`** — they are huge.

```bash
rsync -avz --progress \
  -e "ssh -i /path/to/your-key.pem" \
  --exclude '.venv' \
  --exclude 'data' \
  --exclude '__pycache__' \
  --exclude '.git' \
  ~/teach/rag_workshop_live/ \
  ec2-user@YOUR_EC2_PUBLIC_IP:/tmp/rag_workshop/
```

On EC2:

```bash
sudo mkdir -p /opt/rag-workshop
sudo cp -r /tmp/rag_workshop/. /opt/rag-workshop/
sudo chown -R ec2-user:ec2-user /opt/rag-workshop
cd /opt/rag-workshop
```

**Why:** `/opt/rag-workshop` is the standard path for workshops and scripts.

### Step 5.4 — Create `infra/.env` on EC2

```bash
cd /opt/rag-workshop
cp infra/env.ec2.example infra/.env
nano infra/.env
```

Set at minimum:

```env
OPENAI_API_KEY=sk-...
AWS_REGION=ap-south-1
S3_BUCKET="your-bucket-name"
DYNAMODB_TABLE=rag-doc-metadata
REDIS_URL=rediss://YOUR-ELASTICACHE-ENDPOINT:6379/0
CHROMA_HOST=chroma
CHROMA_PORT=8000
```

**Why:** Compose loads this file into the app container; empty `S3_BUCKET` forces local-only storage.

### Step 5.5 — Test Redis from EC2

```bash
sudo dnf install -y redis6
redis6-cli -h YOUR-ELASTICACHE-HOST -p 6379 --tls ping
```

Expected: `PONG`

**Why:** Confirms security groups and VPC before spending time on Docker builds.

### Step 5.6 — Build and start containers

```bash
cd /opt/rag-workshop/infra
docker compose build app
docker compose up -d
docker compose ps
```

All should show **Up**: `chroma`, `app`, `nginx`.

If prompted to recreate volume `infra_chroma_data`, answer **`N`** to keep existing vectors.

**Why:**

- **chroma** — vector database (persistent volume).
- **app** — Streamlit + LangGraph (slim image).
- **nginx** — exposes port 80 to the internet.

### Step 5.7 — Open the app

On your laptop browser:

```text
http://YOUR_EC2_PUBLIC_IP
```

**Why:** nginx proxies port 80 → Streamlit on 8501 inside Docker.

On EC2, verify:

```bash
curl -I http://localhost
```

---

## Part 6 — Ingest documents on EC2

### Step 6.1 — Copy sample docs to EC2

From Mac:

```bash
scp -i /path/to/your-key.pem -r ~/teach/rag_workshop_live/mydocs \
  ec2-user@YOUR_EC2_PUBLIC_IP:/opt/rag-workshop/mydocs
```

**Why:** Ingest container mounts `/mydocs` read-only.

### Step 6.2 — Run ingestion container

On EC2:

```bash
cd /opt/rag-workshop/infra
docker compose --profile ingest run --rm ingest -- --path /mydocs --force
```

**Why:** Ingest image includes Docling (large). App image stays small. `--force` re-indexes even if hash unchanged (good for demos).

### Step 6.3 — Verify logs and AWS

Good log lines:

- `Uploaded raw file to s3://...`
- `Saved metadata for doc_id=...`
- `Upserted N chunks into Chroma`

Bad sign:

- `local_store` / `local_metadata_store` → fix `S3_BUCKET` and `DYNAMODB_TABLE` in `infra/.env`.

CLI checks on EC2:

```bash
aws s3 ls s3://your-bucket-name/raw/ --recursive
aws s3 ls s3://your-bucket-name/markdown/ --recursive
aws dynamodb scan --table-name rag-doc-metadata --max-items 3
```

**Why:** Proves the full ingestion path touched all three stores.

---

## Part 7 — Demo the query pipeline (class script)

1. Open `http://YOUR_EC2_PUBLIC_IP`.
2. Ask: *“What is in my document?”* (or a specific fact from the PDF).
3. Show sidebar session id; click **New conversation** to show new session.
4. On EC2, list Redis keys:

```bash
redis6-cli -h YOUR-ELASTICACHE-HOST -p 6379 --tls KEYS "rag:chat:*"
```

5. Explain LangGraph nodes (whiteboard):

   `load_history` → `retrieve` → `rerank` → `answer` → `persist_history`

**Why each node:**

| Node | Why |
|------|-----|
| load_history | Gives GPT prior turns from Redis |
| retrieve | Gets candidate chunks (hybrid) |
| rerank | Reduces noise before the prompt |
| answer | GPT-4o with grounded context only |
| persist_history | Saves turn for next message |

---

## Part 8 — What runs where (summary table)

| Component | Runs on | Persists |
|-----------|---------|----------|
| Streamlit + LangGraph | EC2 container `app` | — |
| Chroma | EC2 container `chroma` | Docker volume `chroma_data` |
| nginx | EC2 container `nginx` | — |
| S3 | AWS | Until you delete bucket |
| DynamoDB | AWS | Until you delete table |
| Redis | ElastiCache | Until cluster deleted |
| Docling ingest | EC2 one-shot container `ingest` | — |

---

## Part 9 — Teaching exercises (optional)

1. **Break retrieval:** Ask a question before ingestion → show “no relevant documents”.
2. **BM25 vs dense:** Ask with an exact rare word vs a paraphrase; discuss hybrid value.
3. **Empty Redis:** Clear a session key; show history lost but Chroma answers still work.
4. **Wrong Chroma client version:** Show `KeyError('_type')` then fix pin to `0.6.3` and rebuild app.
5. **SOLID:** Replace `S3ObjectStore` with `LocalObjectStore` via env only — no pipeline code change.

---

## Part 10 — Troubleshooting cheat sheet

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Browser cannot open EC2 IP | HTTP only IPv6, or SG wrong | Add IPv4 rule `0.0.0.0/0` on port 80 |
| `KeyError('_type')` in chat | Chroma client ≠ server version | `chromadb==0.6.3` in requirements, rebuild `app` |
| Ingest uses `local_store` | Empty `S3_BUCKET` in `infra/.env` | Set bucket name, re-run ingest |
| Redis `PONG` fails | SG or wrong VPC | Same VPC; `rag-redis-sg` allows 6379 from `rag-ec2-sg` |
| AccessDenied on S3/DynamoDB | IAM policy or role | Attach `rag-ec2-role` to instance; fix bucket ARN in policy |
| Docker volume prompt | Compose metadata drift | Answer `N`, or `docker compose restart app` after rebuild |
| Disk full on build | Copied `.venv` or full `requirements.txt` on small disk | rsync excludes; use `requirements-app.txt` for app; 30+ GiB root |

---

## Part 11 — After the workshop (cleanup)

Delete in order: EC2 instance → EBS volumes → ElastiCache → S3 bucket (empty first) → DynamoDB table → SSM parameters → security groups → IAM role/policy.

**Why order:** Dependencies block deletion if resources still reference each other.

---

## Part 12 — Quick copy checklist (reference → teaching folder)

Use this when preparing a new cohort:

```bash
REF=/Users/mac/Downloads/rag_workshop
DEST=~/teach/rag_workshop_live

# Config & domain
cp "$REF/.env.example" "$REF/requirements.txt" "$REF/requirements-app.txt" "$DEST/"
cp "$REF/rag/config.py" "$DEST/rag/"
cp "$REF/rag/domain/"*.py "$DEST/rag/domain/"

# Storage
cp "$REF/rag/storage/"*.py "$DEST/rag/storage/"

# Ingestion
cp "$REF/rag/ingestion/"*.py "$DEST/rag/ingestion/"
cp "$REF/scripts/ingest.py" "$DEST/scripts/"

# Retrieval & agent
cp "$REF/rag/retrieval/"*.py "$DEST/rag/retrieval/"
cp "$REF/rag/agent/"*.py "$DEST/rag/agent/"

# UI & infra
cp "$REF/app/main.py" "$DEST/app/"
cp -r "$REF/infra/"* "$DEST/infra/"
cp -r "$REF/tests/"* "$DEST/tests/" 2>/dev/null || true
```

Then teach **in the order of Part 3**, not all at once.

---

## Related docs in this repo

| File | Use for |
|------|---------|
| [steps.md](steps.md) | Linear EC2 deployment checklist |
| [aws.readme.md](aws.readme.md) | S3/DynamoDB/IAM from laptop |
| [README.md](README.md) | Architecture and design decisions |

---

*End of instructor guide.*
