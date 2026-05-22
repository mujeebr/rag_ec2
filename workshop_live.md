# RAG Workshop — Live Script (build from scratch + EC2 deploy)

Follow this document **in order** during the workshop. You create **every file manually** (new file in your IDE, then paste or type the code). You are **not** running `cp` between two repo folders on disk.

**Prepare before class:** Have the finished project on your laptop as a **private reference** (only you/instructor). In class, students create the same paths from zero and paste code block by block as you explain.

**We do not create or teach the `tests/` folder.**

**AWS region (all steps):** `ap-south-1` (Mumbai) — one region everywhere.

---

## Before you start — instructor checklist

| Item | Why you need it |
|------|----------------|
| Finished code on your machine (reference) | You paste from it while students build |
| OpenAI API key | Embeddings + GPT-4o answers |
| AWS account (IAM user, not root) | Console + CLI for S3, DynamoDB, EC2, Redis |
| Sample PDF/DOCX in `mydocs/` | Live ingest + chat demo |
| `.pem` key for EC2 | SSH into the server |
| Architecture slide (Part 2) | Students see the big picture first |

**Suggested timing**

| Block | Time | Section |
|-------|------|---------|
| Folders + code files | 3–4 h | Parts 1–3 |
| AWS resources | 1–1.5 h | Part 4 |
| EC2 deploy + demo | 1.5–2 h | Parts 5–6 |

**Student worksheet** — fill in during the workshop:

| Item | Your value |
|------|------------|
| AWS account ID | |
| S3 bucket name | |
| DynamoDB table | `rag-doc-metadata` |
| EC2 public IP | |
| ElastiCache hostname | |
| Redis URL | `rediss://HOST:6379/0` or `redis://...` |
| SSH key path | |
| Project root folder | e.g. `~/rag_workshop_live` |

---

# Part 1 — Create the project from nothing

## Step 1 — Create the project root folder

**Do:**

```bash
mkdir -p ~/rag_workshop_live
cd ~/rag_workshop_live
```

**Purpose:** One clean directory for the whole workshop. Everything below lives inside this folder.

---

## Step 2 — Create the folder tree (empty directories)

**Do:**

```bash
mkdir -p app
mkdir -p rag/domain rag/ingestion rag/retrieval rag/agent rag/storage
mkdir -p scripts infra/nginx infra/scripts mydocs
```

**Purpose:**

| Folder | Role in the system |
|--------|-------------------|
| `rag/ingestion/` | **Ingestion** — PDF → Markdown → chunks → embeddings |
| `rag/retrieval/` | **Query** — search Chroma + BM25 |
| `rag/agent/` | **Generation** — LangGraph + GPT answers |
| `rag/storage/` | S3, DynamoDB, Chroma, Redis adapters |
| `rag/domain/` | Shared data classes |
| `app/` | Streamlit chat UI |
| `scripts/` | CLI to run ingestion |
| `infra/` | Docker + nginx for EC2 |
| `mydocs/` | Sample documents to ingest |

---

## Step 3 — Create empty `__init__.py` files

**Do** (one empty file per path):

```bash
touch rag/__init__.py
touch rag/domain/__init__.py
touch rag/ingestion/__init__.py
touch rag/retrieval/__init__.py
touch rag/agent/__init__.py
touch rag/storage/__init__.py
touch app/__init__.py
```

**Purpose:** Python only imports `rag.config`, `rag.ingestion.pipeline`, etc. if folders are **packages**. Empty `__init__.py` is enough to start.

Later you may add exports to some `__init__.py` files (Steps 36, 45, 51).

---

# Part 2 — Architecture (explain before coding, ~10 min)

Draw on the board:

```text
INGEST (run once per document set):
  mydocs/ → Docling → S3 (files) + DynamoDB (metadata) + Chroma (vectors)

QUERY (every chat message):
  Browser → Streamlit → LangGraph → retrieve (Chroma + BM25) → GPT-4o → Redis (history)
```

**Purpose of each AWS piece (say this clearly):**

| Service | Purpose |
|---------|---------|
| **S3** | Permanent store for original files and cleaned Markdown |
| **DynamoDB** | Registry of which documents exist; stores content hash to avoid re-embedding unchanged files |
| **Chroma (on EC2)** | Vector database for semantic “similar meaning” search |
| **ElastiCache Redis** | Remembers chat per session (Streamlit alone forgets on refresh) |
| **EC2** | One server that runs Docker: UI + Chroma + nginx |
| **Security groups** | Firewall rules: who can SSH, who can open the website, who can talk to Redis |

---

# Part 3 — Create each file manually (in order)

**How to run every step below:**

1. In VS Code / Cursor: **New File** → save with the exact path shown.
2. Paste the full file content from your **prepared reference** (or type in front of the class for short files).
3. Read the **Purpose** aloud so students know *why* the file exists.
4. Save. Move to the next file.

---

## Block A — Project config and dependencies

### Step 4 — Create `.env.example`

**Path:** `.env.example` (project root)

**Purpose:** Documents every environment variable students must set (OpenAI, AWS, Chroma, Redis). Safe to commit to git — no real secrets.

**What it contains:** `OPENAI_API_KEY`, `S3_BUCKET`, `DYNAMODB_TABLE`, `CHROMA_*`, `REDIS_URL`, chunk sizes, retrieval `top_k` values.

---

### Step 5 — Create `.gitignore`

**Path:** `.gitignore`

**Purpose:** Stops git from tracking `.env` (secrets), `.venv`, `data/`, and `__pycache__`.

---

### Step 6 — Create `requirements.txt`

**Path:** `requirements.txt`

**Purpose:** Python packages for **ingestion** (includes **Docling** and heavy ML deps). Used by `infra/Dockerfile.ingest` on EC2.

**Important line to mention:** `chromadb==0.6.3` — must match the Chroma Docker image version (avoids `KeyError('_type')` in chat).

---

### Step 7 — Create `requirements-app.txt`

**Path:** `requirements-app.txt`

**Purpose:** Slimmer dependencies for the **chat app** only (Streamlit, LangGraph, Chroma client — no Docling). Keeps EC2 Docker build smaller and faster.

---

### Step 8 — Create `pyproject.toml` (optional)

**Path:** `pyproject.toml`

**Purpose:** Project name, Python version, and tool config. Optional in a live workshop.

---

### Step 9 — Create `.env` (local secrets, do not commit)

**Path:** `.env` (project root — same level as `.env.example`)

**Do:** Copy structure from `.env.example` and set:

```env
OPENAI_API_KEY=sk-your-real-key
```

Leave `S3_BUCKET` and `DYNAMODB_TABLE` empty until AWS is ready (local fallbacks will be used).

**Purpose:** `rag/config.py` loads settings from this file at runtime.

---

## Block B — Configuration and domain models

### Step 10 — Create `rag/config.py`

**Path:** `rag/config.py`

**Purpose:** Single `Settings` class (Pydantic) that reads `.env`. Every other module asks `get_settings()` instead of reading os.environ scattered everywhere.

**Key ideas to explain:** `use_cloud_storage`, `use_dynamodb`, `use_redis` properties turn AWS on when bucket/table/Redis URL are set.

---

### Step 11 — Create `rag/domain/models.py`

**Path:** `rag/domain/models.py`

**Purpose:** Data shapes for **ingestion**: `SourceDocument`, `ChunkRecord`, `DocumentMetadata`, `IngestionResult`.

---

### Step 12 — Create `rag/domain/query_models.py`

**Path:** `rag/domain/query_models.py`

**Purpose:** Data shapes for **query/generation**: `RetrievedChunk` (search hit), `ChatMessage` (user/assistant turn).

---

### Step 13 — Create `rag/domain/__init__.py`

**Path:** `rag/domain/__init__.py`

**Purpose:** Re-export domain classes so other modules can import cleanly (paste exports from reference).

---

## Block C — Storage layer (ingestion + query both use this)

### Step 14 — Create `rag/storage/protocols.py`

**Path:** `rag/storage/protocols.py`

**Purpose:** Abstract interfaces `IObjectStore`, `IMetadataStore`, `IVectorStore`. **Why interfaces?** Same ingestion code works with S3 or local disk — only the implementation changes.

---

### Step 15 — Create `rag/storage/chat_protocols.py`

**Path:** `rag/storage/chat_protocols.py`

**Purpose:** Interface `IChatHistoryStore` for Redis vs local JSON chat files.

---

### Step 16 — Create `rag/storage/s3_store.py`

**Path:** `rag/storage/s3_store.py`

**Purpose:** Uploads `raw/{doc_id}/...` and `markdown/{doc_id}.md` to **S3** during ingestion.

---

### Step 17 — Create `rag/storage/local_store.py`

**Path:** `rag/storage/local_store.py`

**Purpose:** Same as S3 but copies files under `data/raw` and `data/markdown` when `S3_BUCKET` is empty — **local dev without AWS**.

---

### Step 18 — Create `rag/storage/dynamodb_store.py`

**Path:** `rag/storage/dynamodb_store.py`

**Purpose:** Saves one row per document in **DynamoDB** (`doc_id`, hash, chunk count, S3 keys).

---

### Step 19 — Create `rag/storage/local_metadata_store.py`

**Path:** `rag/storage/local_metadata_store.py`

**Purpose:** JSON file `data/metadata.json` when DynamoDB is not configured.

---

### Step 20 — Create `rag/storage/chroma_client.py`

**Path:** `rag/storage/chroma_client.py`

**Purpose:** Connects to Chroma: **HTTP** when `CHROMA_HOST=chroma` on EC2, or **local folder** on laptop.

---

### Step 21 — Create `rag/storage/chroma_store.py`

**Path:** `rag/storage/chroma_store.py`

**Purpose:** Writes and deletes **vectors** in Chroma during ingestion; query side reads via same collection.

---

### Step 22 — Create `rag/storage/redis_chat_store.py`

**Path:** `rag/storage/redis_chat_store.py`

**Purpose:** Stores chat messages in **ElastiCache Redis** (`rag:chat:{session_id}`). Supports `rediss://` for TLS.

---

### Step 23 — Create `rag/storage/local_chat_store.py`

**Path:** `rag/storage/local_chat_store.py`

**Purpose:** One JSON file per session under `data/sessions/` when Redis is not configured.

---

### Step 24 — Create `rag/storage/factory.py`

**Path:** `rag/storage/factory.py`

**Purpose:** Functions `build_object_store()`, `build_metadata_store()`, `build_vector_store()`, `build_chat_history_store()` — pick cloud vs local from `Settings`.

---

### Step 25 — Create `rag/storage/__init__.py`

**Path:** `rag/storage/__init__.py`

**Purpose:** Optional exports for convenience imports.

---

## Block D — Ingestion pipeline (`rag/ingestion/`)

### Step 26 — Create `rag/ingestion/protocols.py`

**Path:** `rag/ingestion/protocols.py`

**Purpose:** One small interface per step (convert, clean, chunk, embed, discover). Pipeline depends on **abstractions**, not concrete classes (SOLID).

---

### Step 27 — Create `rag/ingestion/file_discovery.py`

**Purpose:** Finds PDF, DOCX, HTML, etc. under a folder and assigns a stable `doc_id`.

---

### Step 28 — Create `rag/ingestion/converter.py`

**Purpose:** **Docling** turns binary documents into Markdown.

---

### Step 29 — Create `rag/ingestion/cleaner.py`

**Purpose:** Normalizes Markdown (blank lines, spaces) before hashing.

---

### Step 30 — Create `rag/ingestion/loader.py`

**Purpose:** Wraps full Markdown as one record before splitting into chunks.

---

### Step 31 — Create `rag/ingestion/chunker.py`

**Purpose:** Splits long text into overlapping chunks (`CHUNK_SIZE`, `CHUNK_OVERLAP`).

---

### Step 32 — Create `rag/ingestion/embedder.py`

**Purpose:** Calls OpenAI **embeddings** API in batches.

---

### Step 33 — Create `rag/ingestion/hashing.py`

**Purpose:** SHA-256 hash of content — skip re-ingest if document unchanged.

---

### Step 34 — Create `rag/ingestion/pipeline.py`

**Purpose:** **Orchestrator** — runs all ingestion steps in order for each file.

---

### Step 35 — Create `rag/ingestion/factory.py`

**Purpose:** Builds `IngestionPipeline` with all concrete implementations wired from settings.

---

### Step 36 — Create `rag/ingestion/__init__.py`

**Purpose:** Exports `IngestionPipeline`.

---

### Step 37 — Create `scripts/ingest.py`

**Path:** `scripts/ingest.py`

**Purpose:** Command-line entry: `python scripts/ingest.py --path ./mydocs --force`

**Demo later on EC2:** `docker compose --profile ingest run --rm ingest -- --path /mydocs --force`

---

## Block E — Retrieval + generation (`rag/retrieval/` + `rag/agent/`)

### Step 38 — Create `rag/retrieval/protocols.py`

**Purpose:** `IRetriever` and `IReranker` interfaces.

---

### Step 39 — Create `rag/retrieval/dense_retriever.py`

**Purpose:** **Semantic** search — embed the question, query Chroma by similarity.

---

### Step 40 — Create `rag/retrieval/bm25_retriever.py`

**Purpose:** **Keyword** search — good for exact names, IDs, rare terms.

---

### Step 41 — Create `rag/retrieval/rrf.py`

**Purpose:** **Reciprocal Rank Fusion** — merges dense + BM25 rankings into one list.

---

### Step 42 — Create `rag/retrieval/hybrid_retriever.py`

**Purpose:** Runs both retrievers and fuses results (hybrid RAG).

---

### Step 43 — Create `rag/retrieval/reranker.py`

**Purpose:** Keeps only the best **top-k** chunks before sending context to GPT.

---

### Step 44 — Create `rag/retrieval/factory.py`

**Purpose:** Builds hybrid retriever + reranker from settings.

---

### Step 45 — Create `rag/retrieval/__init__.py`

**Purpose:** Package exports.

---

### Step 46 — Create `rag/agent/state.py`

**Purpose:** LangGraph **state** fields: `session_id`, `question`, `history`, chunks, `answer`.

---

### Step 47 — Create `rag/agent/prompts.py`

**Purpose:** System prompt and helpers to format context + chat history for GPT.

---

### Step 48 — Create `rag/agent/graph.py`

**Purpose:** **LangGraph workflow** — the heart of generation:

`load_history` → `retrieve` → `rerank` → `answer` → `persist_history`

---

### Step 49 — Create `rag/agent/factory.py`

**Purpose:** Builds `RAGAgent` with retriever, reranker, Redis store, and GPT-4o.

---

### Step 50 — Create `rag/agent/__init__.py`

**Purpose:** Exports `RAGAgent`.

---

### Step 51 — Create `rag/__init__.py`

**Purpose:** Top-level package version string (optional).

---

## Block F — Streamlit UI (generation front door)

### Step 52 — Create `app/main.py`

**Path:** `app/main.py`

**Purpose:** **Streamlit chat UI** — what users see in the browser. Calls `agent.stream()` for each question.

**Run locally (optional):** `streamlit run app/main.py` (needs Chroma + ingest done first).

---

## Block G — Docker and EC2 infrastructure

### Step 53 — Create `infra/docker-compose.yml`

**Purpose:** Defines services on the server:

| Service | Purpose |
|---------|---------|
| `chroma` | Vector DB container (persistent volume) |
| `app` | Streamlit + LangGraph |
| `nginx` | Public HTTP port 80 → app |
| `ingest` (profile) | One-shot Docling ingest container |

---

### Step 54 — Create `infra/Dockerfile.app`

**Purpose:** Recipe to build the **app** image from `requirements-app.txt`.

---

### Step 55 — Create `infra/Dockerfile.ingest`

**Purpose:** Recipe to build the **ingest** image from `requirements.txt` (includes Docling).

---

### Step 56 — Create `infra/nginx/nginx.conf`

**Purpose:** Reverse proxy so students open `http://EC2-IP` instead of `:8501`.

---

### Step 57 — Create `infra/env.ec2.example`

**Purpose:** Template for secrets on the server — copy to `infra/.env` on EC2 (never commit real `.env`).

---

### Step 58 — Create `infra/iam-ec2-role-policy.json`

**Purpose:** JSON policy you paste in **IAM** when creating the EC2 role (S3 + DynamoDB + optional SSM). Replace bucket name and account ID placeholders.

---

### Step 59 — Create `infra/scripts/fetch-ssm-env.sh` (optional)

**Purpose:** On EC2, pull OpenAI key and Redis URL from **SSM Parameter Store** instead of typing secrets in nano.

---

### Step 60 — Add sample documents to `mydocs/`

**Do:** Copy one or more PDF/DOCX files into `mydocs/` (e.g. a CV or handbook).

**Purpose:** Real content for the live ingest + “ask my document” demo.

---

## Block H — Optional quick check on laptop (10 min)

```bash
cd ~/rag_workshop_live
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-app.txt
python -c "from rag.config import get_settings; print(get_settings())"
```

**Purpose:** Confirms folder layout and imports work **before** you move to AWS. Full ingest on laptop is optional (Docling is heavy); main ingest runs on EC2.

---

# Part 4 — AWS setup (console) — with purpose for every step

Do this **after** all code files exist locally. Upload the project to EC2 in Part 5.

---

## Step 61 — Create an IAM user for your laptop (optional)

**Do:** IAM → Users → Create `rag-dev` → programmatic access → attach S3 + DynamoDB policies (or custom least privilege).

**Purpose:** You should not use the AWS **root** account daily. An IAM user limits damage if keys leak and matches how teams work in production.

```bash
aws configure
aws sts get-caller-identity
```

---

## Step 62 — Create S3 bucket

**Do:** S3 → Create bucket → unique name → region `ap-south-1` → block all public access.

**Purpose:** **S3** is the durable file cabinet for raw uploads and cleaned Markdown. EC2 disks can be wiped; S3 keeps document files safe and versionable.

```bash
aws s3 ls s3://YOUR-BUCKET-NAME/
```

---

## Step 63 — Create DynamoDB table

**Do:** DynamoDB → Create table → name `rag-doc-metadata` → partition key `doc_id` (String) → on-demand capacity.

**Purpose:** Fast lookup of **which documents are indexed**, their **content hash** (skip re-embed if unchanged), and **chunk counts**. Not for vectors — that is Chroma.

---

## Step 64 — Create security group for EC2 (`rag-ec2-sg`)

**Do:** EC2 → Security Groups → Create:

| Inbound | Port | Source | Purpose |
|---------|------|--------|---------|
| SSH | 22 | **My IP** | You administer the server securely |
| HTTP | 80 | **0.0.0.0/0** (IPv4) | Students open the chat UI in a browser |

**Purpose of a security group:** It is a **virtual firewall** attached to the EC2 instance. Without it, AWS blocks all traffic by default.  
**Why SSH only from My IP?** Reduces brute-force attacks on port 22.  
**Why HTTP open to the world?** The workshop demo is a public web UI on port 80 (nginx). For production you would use HTTPS and tighter rules.

**Important:** Allow **IPv4** `0.0.0.0/0`, not only IPv6 `::/0`, or many students cannot reach the site.

---

## Step 65 — Create security group for Redis (`rag-redis-sg`)

**Do:** Create `rag-redis-sg` in the **same VPC**. One inbound rule:

| Type | Port | Source | Purpose |
|------|------|--------|---------|
| Custom TCP | 6379 | Security group **rag-ec2-sg** | Only EC2 can talk to Redis |

**Purpose:** **ElastiCache** must not be reachable from the public internet. Only your app server (EC2) needs Redis. Linking the source to `rag-ec2-sg` means: “allow traffic only from instances that wear the EC2 security group.”

---

## Step 66 — Create ElastiCache Redis cluster

**Do:** ElastiCache → Redis OSS → Create → name `rag-redis` → `cache.t3.micro` → attach `rag-redis-sg` → wait **Available** → copy **primary endpoint** hostname.

**Purpose:** Streamlit HTTP requests are **stateless**. Without Redis, every refresh loses chat history. Redis stores `rag:chat:{session_id}` lists so the LangGraph `load_history` node sees prior turns.

**Redis URL:**

```text
redis://HOST:6379/0          # no TLS
rediss://HOST:6379/0         # TLS (common on ElastiCache)
```

Use `rediss://` if encryption in transit is enabled.

---

## Step 67 — Create IAM role for EC2 (`rag-ec2-role`)

**Do:**

1. IAM → Policies → Create `rag-ec2-policy` (JSON from `infra/iam-ec2-role-policy.json` — fix bucket ARN and account ID).
2. IAM → Roles → Create role → trusted entity **EC2** → attach `rag-ec2-policy` → name `rag-ec2-role`.

**Purpose:** The **application on EC2** must call S3 and DynamoDB **without** embedding access keys in code or git. An **instance profile** gives the EC2 machine temporary AWS credentials automatically. This is the secure production pattern.

---

## Step 68 — SSM Parameter Store (optional)

**Do:** Systems Manager → Parameter Store → create SecureString parameters for OpenAI key, Redis URL, bucket name, table name under `/rag/...`.

**Purpose:** Keeps secrets out of shell history and screenshots when you `nano infra/.env` on a shared screen. EC2 role must allow `ssm:GetParameter` (in policy JSON).

---

## Step 69 — Launch EC2 instance

**Do:** EC2 → Launch instance:

| Setting | Value | Purpose |
|---------|-------|---------|
| Name | `rag-workshop` | Identify the server |
| AMI | Amazon Linux 2023 | Matches workshop scripts (`dnf`, `ec2-user`) |
| Type | `t3.large` | Enough RAM for Docker + Chroma + builds |
| Key pair | Create/download `.pem` | SSH access |
| VPC / subnet | Default, **public** | Instance gets a public IP for browser demo |
| Security group | `rag-ec2-sg` | Apply firewall rules from Step 64 |
| IAM instance profile | `rag-ec2-role` | S3/DynamoDB access from Step 67 |
| Disk | 30–50 GiB gp3 | Docker images and Chroma volume need space |

**Purpose of EC2 here:** One virtual machine that runs **all app containers** together (Chroma + Streamlit + nginx). Simpler than Kubernetes for a workshop.

Copy **Public IPv4** to the student worksheet.

---

## Step 70 — Extra EBS volume (optional)

**Do:** Create 50 GiB volume in the **same Availability Zone** → attach to instance as `/dev/xvdf`.

**Purpose:** Root disk can fill up during `docker compose build` (especially ingest image). Extra volume mounted at `/var/lib/rag` gives headroom for images and Chroma data.

---

# Part 5 — Deploy on EC2 (from your laptop to the server)

## Step 71 — SSH into the server

```bash
chmod 400 ~/Downloads/your-key.pem
ssh -i ~/Downloads/your-key.pem ec2-user@YOUR_EC2_PUBLIC_IP
```

**Purpose:** All following commands run **on the server** unless labeled “on laptop.”

---

## Step 72 — Install Docker and Compose on EC2

**On EC2:**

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

**Purpose:** Docker runs Chroma, the app, and nginx as isolated services defined in `infra/docker-compose.yml`. Compose starts them together with one command.

---

## Step 73 — Mount extra disk (if Step 70)

**On EC2:**

```bash
sudo mkfs -t xfs /dev/xvdf
sudo mkdir -p /var/lib/rag
sudo mount /dev/xvdf /var/lib/rag
sudo chown -R ec2-user:ec2-user /var/lib/rag
echo '/dev/xvdf /var/lib/rag xfs defaults,nofail 0 2' | sudo tee -a /etc/fstab
```

**Purpose:** Persistent space for Docker volumes so a full root disk does not break the workshop mid-class.

---

## Step 74 — Upload your project to EC2

**On laptop** (new terminal — not inside SSH):

```bash
cd ~/rag_workshop_live
rsync -avz --progress \
  -e "ssh -i ~/Downloads/your-key.pem" \
  --exclude '.venv' \
  --exclude 'data' \
  --exclude '__pycache__' \
  --exclude '.git' \
  --exclude '.env' \
  ./ ec2-user@YOUR_EC2_PUBLIC_IP:/tmp/rag_workshop/
```

**On EC2:**

```bash
sudo mkdir -p /opt/rag-workshop
sudo cp -r /tmp/rag_workshop/. /opt/rag-workshop/
sudo chown -R ec2-user:ec2-user /opt/rag-workshop
cd /opt/rag-workshop
```

**Purpose:** You built the project on your laptop; now it must live on the server. **Exclude** `.venv` and `data/` — they are huge. Docker installs dependencies inside images on EC2.

**Do not upload `.env` with rsync** — create secrets only on the server (next step).

---

## Step 75 — Create `infra/.env` on the server

**On EC2:**

```bash
cd /opt/rag-workshop
cp infra/env.ec2.example infra/.env
nano infra/.env
```

Set real values:

```env
OPENAI_API_KEY=sk-...
AWS_REGION=ap-south-1
S3_BUCKET="your-bucket-name"
DYNAMODB_TABLE=rag-doc-metadata
REDIS_URL=rediss://your-elasticache-host:6379/0
CHROMA_HOST=chroma
CHROMA_PORT=8000
```

**Purpose:** Compose injects these variables into the **app** and **ingest** containers. `CHROMA_HOST=chroma` is the Docker service name, not `localhost`.

---

## Step 76 — Test Redis connectivity from EC2

**On EC2:**

```bash
sudo dnf install -y redis6
redis6-cli -h YOUR-ELASTICACHE-HOST -p 6379 --tls ping
```

Expected: `PONG`

**Purpose:** Prove **security groups and VPC** are correct **before** a 15-minute Docker build. If this fails, fix Steps 64–66 first.

---

## Step 77 — Build and start containers

**On EC2:**

```bash
cd /opt/rag-workshop/infra
docker compose build app
docker compose up -d
docker compose ps
```

**Purpose:**

| Container | Role |
|-----------|------|
| `chroma` | Vector database for retrieval |
| `app` | Streamlit + LangGraph + GPT |
| `nginx` | Public port 80 |

If prompted to recreate volume `infra_chroma_data`, answer **`N`** to keep existing vectors.

---

## Step 78 — Verify the website

**On EC2:**

```bash
curl -I http://localhost
```

**On laptop browser:** `http://YOUR_EC2_PUBLIC_IP`

**Purpose:** End-to-end proof that nginx → Streamlit is wired. Students see the RAG Workshop Chat page.

---

# Part 6 — Ingest documents and live demo

## Step 79 — Ensure `mydocs` is on the server

Copy PDFs into `/opt/rag-workshop/mydocs` if they were not in rsync.

**Purpose:** Ingest container reads `/mydocs` mounted from the host.

---

## Step 80 — Run ingestion on EC2

**On EC2:**

```bash
cd /opt/rag-workshop/infra
docker compose --profile ingest run --rm ingest -- --path /mydocs --force
```

**Purpose:** Runs the **ingestion pipeline** you built in `rag/ingestion/` + `scripts/ingest.py`:

1. Docling converts files  
2. S3 stores raw + markdown  
3. OpenAI embeds chunks  
4. Chroma stores vectors  
5. DynamoDB stores metadata  

**Success logs:** `s3://...`, `Saved metadata`, `Upserted N chunks`.  
**Failure sign:** `local_store` means `S3_BUCKET` is empty in `infra/.env`.

---

## Step 81 — Verify AWS data

**On EC2:**

```bash
aws s3 ls s3://YOUR-BUCKET/raw/ --recursive
aws s3 ls s3://YOUR-BUCKET/markdown/ --recursive
aws dynamodb scan --table-name rag-doc-metadata --max-items 5
```

**Purpose:** Show students the **three stores**: files in S3, metadata in DynamoDB, vectors inside Chroma (on disk/volume).

---

## Step 82 — Live generation demo

1. Open `http://YOUR_EC2_PUBLIC_IP`  
2. Ask a question that requires the ingested document (e.g. “What is this person’s education?”)  
3. Explain the path aloud: **Streamlit** → **LangGraph** (`rag/agent/graph.py`) → **hybrid retrieval** → **GPT-4o** → answer → **Redis** history  
4. Click **New conversation** — new `session_id`, empty history  

**Optional — show Redis has messages:**

```bash
redis6-cli -h YOUR-ELASTICACHE-HOST -p 6379 --tls KEYS "rag:chat:*"
```

**Purpose:** Connect the code students wrote to visible behavior in browser + AWS consoles.

---

# Part 7 — Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `KeyError('_type')` in chat | Chroma Python client ≠ server version | `chromadb==0.6.3` in `requirements-app.txt`; rebuild app image |
| Browser cannot open EC2 IP | HTTP not allowed on IPv4 | Add `0.0.0.0/0` port 80 on `rag-ec2-sg` |
| Redis `PONG` fails | Wrong SG or VPC | EC2 and ElastiCache same VPC; 6379 from `rag-ec2-sg` only |
| Ingest logs `local_store` | No S3 bucket in `infra/.env` | Set `S3_BUCKET`; re-run ingest |
| Docker build disk full | Root volume too small | Expand EBS; exclude `.venv` from upload |
| Empty / wrong answers | No ingest or empty Chroma | Run Step 80; check `docker compose logs app` |

---

# Part 8 — After the workshop

**Update code:** Edit files locally → rsync again (Step 74) → on EC2: `docker compose build app` → `docker compose up -d app`

**Tear down AWS (save cost):** Terminate EC2 → delete volumes → delete ElastiCache → empty and delete S3 bucket → delete DynamoDB table → delete security groups → delete IAM role/policy

---

# Appendix — File checklist (create manually, no tests)

Tick each file as you create it in the workshop:

```text
[ ] .env.example
[ ] .gitignore
[ ] requirements.txt
[ ] requirements-app.txt
[ ] .env (local, not committed)

[ ] rag/config.py
[ ] rag/domain/models.py
[ ] rag/domain/query_models.py
[ ] rag/domain/__init__.py

[ ] rag/storage/protocols.py
[ ] rag/storage/chat_protocols.py
[ ] rag/storage/s3_store.py
[ ] rag/storage/local_store.py
[ ] rag/storage/dynamodb_store.py
[ ] rag/storage/local_metadata_store.py
[ ] rag/storage/chroma_client.py
[ ] rag/storage/chroma_store.py
[ ] rag/storage/redis_chat_store.py
[ ] rag/storage/local_chat_store.py
[ ] rag/storage/factory.py
[ ] rag/storage/__init__.py

[ ] rag/ingestion/* (protocols, discovery, converter, cleaner, loader, chunker, embedder, hashing, pipeline, factory, __init__)
[ ] scripts/ingest.py

[ ] rag/retrieval/* (protocols, dense, bm25, rrf, hybrid, reranker, factory, __init__)
[ ] rag/agent/* (state, prompts, graph, factory, __init__)
[ ] rag/__init__.py

[ ] app/main.py

[ ] infra/docker-compose.yml
[ ] infra/Dockerfile.app
[ ] infra/Dockerfile.ingest
[ ] infra/nginx/nginx.conf
[ ] infra/env.ec2.example
[ ] infra/iam-ec2-role-policy.json
[ ] infra/scripts/fetch-ssm-env.sh (optional)

[ ] mydocs/ (sample PDFs)
```

---

# Appendix — Which folders are ingestion vs generation?

| Ingestion | Generation (query) |
|-----------|-------------------|
| `rag/ingestion/` | `rag/agent/` |
| `scripts/ingest.py` | `rag/retrieval/` |
| `rag/domain/models.py` | `rag/domain/query_models.py` |
| `infra/Dockerfile.ingest` | `app/main.py` |
| `infra/docker-compose.yml` (ingest profile) | `infra/Dockerfile.app` |

**Shared:** `rag/config.py`, `rag/storage/`, `infra/docker-compose.yml` (chroma + app services)

---

*End of workshop_live.md — build every file by hand, then deploy on EC2.*
