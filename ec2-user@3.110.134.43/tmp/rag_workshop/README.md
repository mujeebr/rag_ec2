# RAG on EC2 — Execution Plan

A workshop-grade Retrieval-Augmented Generation (RAG) system designed to be deployed seamlessly on a single AWS EC2 instance via Docker Compose. This document is the **execution plan only** — no source code, Dockerfiles, or infrastructure files are produced in this phase. Implementation begins after this plan is approved.

---

## Table of Contents

1. [Goals](#1-goals)
2. [Target Stack](#2-target-stack)
3. [High-Level Architecture](#3-high-level-architecture)
4. [Repository Layout (planned)](#4-repository-layout-planned)
5. [Component Decisions](#5-component-decisions)
6. [EC2 Deployment Plan](#6-ec2-deployment-plan)
7. [Configuration (env vars)](#7-configuration-env-vars)
8. [Build & Run Flow](#8-build--run-flow)
9. [Observability & Ops](#9-observability--ops)
10. [Documented Alternatives](#10-documented-alternatives)
11. [Risks & Mitigations](#11-risks--mitigations)
12. [Deliverable for This Phase](#12-deliverable-for-this-phase)
13. [Implementation Phases (next)](#13-implementation-phases-next)

---

## 1. Goals

- Convert mixed-format documents (PDF, DOCX, HTML, ...) to clean Markdown with **Docling**, store originals + cleaned copies in **S3**.
- Chunk, embed, and index Markdown content into a **Chroma** vector store using **OpenAI** embeddings, with metadata tracked in **DynamoDB**.
- Serve a **Streamlit** chat UI backed by a **LangGraph** agent that performs hybrid retrieval (semantic + BM25), reranks, and answers using **GPT-4o**, with chat history persisted in **Redis**.
- Package the entire system as Docker Compose services that run on a single EC2 instance with one-shot bootstrap.

---

## 2. Target Stack

| Layer            | Choice                                              | Notes                                  |
| ---------------- | --------------------------------------------------- | -------------------------------------- |
| LLM              | OpenAI **GPT-4o**                                   | Claude 3.5 Sonnet documented as alt    |
| Embeddings       | OpenAI **text-embedding-3-small**                   | HuggingFace BGE documented as alt      |
| Vector store     | **Chroma** (server mode, persistent EBS volume)     | pgvector on RDS documented as alt      |
| Doc metadata     | **AWS DynamoDB** (managed)                          | On-demand billing                      |
| File storage     | **AWS S3** (managed)                                | Raw + cleaned Markdown                 |
| Chat history     | **Redis** (containerized)                           | AOF persistence on EBS                 |
| Orchestration    | **LangGraph** agent + hybrid retriever (semantic + BM25) | LLM/cross-encoder rerank          |
| UI               | **Streamlit**                                       | Streamed responses                     |
| Compute          | Single **EC2** instance running **Docker Compose**  | Nginx + Let's Encrypt for TLS          |

---

## 3. High-Level Architecture

```mermaid
flowchart TB
    subgraph ingest [Ingestion Pipeline - run once or on new docs]
        Raw[Raw files PDF/DOCX/HTML] --> Docling[Docling converter]
        Docling --> MD[Cleaned Markdown]
        MD --> S3[(AWS S3)]
        MD --> Loader[LangChain loader + metadata]
        Loader --> Chunker[Recursive/semantic chunker]
        Chunker --> Embed[OpenAI embeddings]
        Embed --> VS[(Chroma vector store)]
        VS --> Dyn[(DynamoDB metadata)]
    end

    subgraph query [Query Pipeline - per user message]
        User[User] --> UI[Streamlit chat UI]
        UI --> Agent[LangGraph agent]
        Agent --> Retr[Hybrid retriever semantic + BM25]
        Retr --> VS
        Retr --> LLM[OpenAI GPT-4o]
        LLM --> Resp[Streamed response]
        Agent <--> Redis[(Redis chat history)]
    end
```

The ingestion pipeline runs on demand (one-shot CLI or scheduled). The query pipeline runs on every user message in the Streamlit UI.

---

## 4. Repository Layout (planned)

```
rag_workshop/
├── app/
│   └── main.py                  # Streamlit UI entrypoint
├── rag/
│   ├── ingestion/               # Docling conversion, S3 upload, loader, chunker, embedder
│   ├── retrieval/               # Chroma client, BM25 index, hybrid retriever, reranker
│   ├── agent/                   # LangGraph state graph, prompts, tool definitions
│   ├── storage/                 # S3, DynamoDB, Redis adapters
│   └── config.py                # Pydantic settings (env-driven)
├── scripts/
│   ├── ingest.py                # CLI to run ingestion on a folder or S3 prefix
│   └── bootstrap_aws.py         # Create S3 bucket + DynamoDB table if missing
├── infra/
│   ├── docker-compose.yml
│   ├── Dockerfile.app           # Streamlit + agent
│   ├── Dockerfile.ingest        # Heavier image with Docling
│   ├── nginx/                   # TLS reverse proxy config
│   └── user-data.sh             # EC2 first-boot script
├── tests/                       # Unit + smoke tests
├── pyproject.toml / requirements.txt
├── .env.example
└── README.md                    # This plan + run instructions
```

---

## 5. Component Decisions

- **Docling**: runs inside the `ingest` container; emits Markdown plus extracted tables.
- **Chunker**: `RecursiveCharacterTextSplitter` (default `chunk_size=1000`, `chunk_overlap=150`) with optional semantic chunker behind a flag.
- **Vector store**: Chroma in server mode, persistent volume `/chroma` mounted from EBS.
- **Hybrid retriever**: dense (Chroma) top-k 20 + BM25 (`rank_bm25`) top-k 20, fused via Reciprocal Rank Fusion, then reranked by an LLM-as-judge or a `bge-reranker` model if cost matters.
- **LangGraph nodes**: `route → retrieve → rerank → answer → persist_history`.
- **Chat history**: Redis list keyed by `session_id`, trimmed to last N turns, summarized when the context budget is exceeded.
- **DynamoDB schema**: PK `doc_id`; attributes `s3_key`, `source`, `title`, `hash`, `chunk_count`, `ingested_at`.
- **S3 layout**:
  - `s3://<bucket>/raw/<doc_id>/...`
  - `s3://<bucket>/markdown/<doc_id>.md`

---

## 6. EC2 Deployment Plan

### Instance & storage
- **Instance type**: `t3.large` (2 vCPU / 8 GB) for the workshop; upgrade to `m6i.xlarge` if Docling load is heavy.
- **AMI**: Amazon Linux 2023.
- **Storage**: 30 GB gp3 root volume + 50 GB gp3 data volume mounted at `/var/lib/rag` (Chroma + Redis persistence).

### Networking & security
- Security group allows:
  - TCP **22** (SSH, restricted to your IP)
  - TCP **443** (HTTPS, public)
  - TCP **80** (HTTP → 443 redirect)
- IAM role attached to the instance with **least-privilege** access to the project's S3 bucket and DynamoDB table only.
- Secrets (e.g. `OPENAI_API_KEY`) stored as **SSM Parameter Store SecureString** values; pulled into `.env` at boot.
- TLS terminated by an Nginx container fronting Streamlit on `8501`, certs provisioned via **Let's Encrypt / Certbot**.

### `user-data.sh` responsibilities (first boot)
1. Install Docker Engine + Compose plugin.
2. Format and mount the data EBS volume; create directories under `/var/lib/rag`.
3. Pull the project repo (or pull pre-built images from **Amazon ECR**).
4. Fetch secrets from SSM into `infra/.env`.
5. `docker compose -f infra/docker-compose.yml up -d`.

### Logs
- Container logs shipped to **CloudWatch Logs** via the `awslogs` Docker logging driver.

---

## 7. Configuration (env vars)

| Variable                | Purpose                                       |
| ----------------------- | --------------------------------------------- |
| `OPENAI_API_KEY`        | OpenAI auth                                   |
| `OPENAI_CHAT_MODEL`     | Default: `gpt-4o`                             |
| `OPENAI_EMBED_MODEL`    | Default: `text-embedding-3-small`             |
| `AWS_REGION`            | e.g. `ap-south-1`                             |
| `S3_BUCKET`             | Bucket for raw + markdown                     |
| `DYNAMODB_TABLE`        | Doc metadata table name                       |
| `CHROMA_HOST`           | Default: `chroma` (compose service name)      |
| `CHROMA_PORT`           | Default: `8000`                               |
| `CHROMA_COLLECTION`     | Collection name                               |
| `REDIS_URL`             | Default: `redis://redis:6379/0`               |
| `CHUNK_SIZE`            | Default: `1000`                               |
| `CHUNK_OVERLAP`         | Default: `150`                                |
| `RETRIEVER_TOP_K`       | Default: `20` per retriever                   |
| `RERANK_TOP_K`          | Default: `5` after fusion + rerank            |

A `.env.example` will ship in the repo and is the source of truth for the full list.

---

## 8. Build & Run Flow

### Local development
```bash
# Bring up Streamlit + agent + Chroma + Redis
docker compose -f infra/docker-compose.yml up
# UI on http://localhost:8501
```

### Ingestion (one-shot)
```bash
# Process every file under ./docs and index it
docker compose -f infra/docker-compose.yml run --rm ingest \
  python scripts/ingest.py --path ./docs
```

### Production (EC2)
- Same `docker-compose.yml` is launched by `user-data.sh` behind Nginx + TLS.
- Re-deploy by SSHing in and running `git pull && docker compose up -d --build`, or by triggering a re-launch of the user-data script.

---

## 9. Observability & Ops

- **Healthchecks**: HTTP healthcheck endpoints on the `app` and `chroma` services; Compose restarts unhealthy containers.
- **Logging**: structured JSON logs via `loguru`, shipped to CloudWatch.
- **Tracing (optional)**: LangSmith tracing toggleable via `LANGCHAIN_TRACING_V2=true` and `LANGCHAIN_API_KEY`.
- **Backups**: nightly cron (host-level) running `aws s3 sync /var/lib/rag/chroma s3://<bucket>/backups/chroma/`.
- **Updates**: re-run `docker compose pull && docker compose up -d` to roll forward.

---

## 10. Documented Alternatives

These will be captured in a README appendix when written so users can swap parts without re-architecting:

- **Vector store**: Chroma → **pgvector on RDS** for stronger durability and SQL access.
- **LLM / Embeddings**: OpenAI → **Anthropic Claude** (chat) and **HuggingFace BGE** (embeddings) for self-hosted, lower-API-cost setups.
- **Compute**: single EC2 + Docker Compose → **ECS/Fargate** (or EKS) once you outgrow a single node or need zero-downtime deploys.

---

## 11. Risks & Mitigations

| Risk                                          | Mitigation                                                                                                |
| --------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| Docling memory spikes on large PDFs           | Run ingestion as a separate container with higher memory limits; consider a Spot-priced batch instance.   |
| OpenAI rate limits during bulk ingestion      | Exponential backoff + batched `embed_documents` calls (chunks of ~100).                                   |
| Chroma single-node durability                 | EBS-backed persistent volume + nightly S3 backup.                                                         |
| Secret leakage                                | Never bake keys into images; pull from SSM Parameter Store at boot only.                                  |
| Cost creep from GPT-4o                        | Cap context window, enforce `max_tokens`, optional fallback to `gpt-4o-mini` for cheap routes.            |
| Stale index after doc updates                 | Track content `hash` per `doc_id` in DynamoDB; re-embed only on hash change.                              |

---

## 12. Deliverable for This Phase

A single `README.md` at the repo root (this file) containing:

- Architecture overview with the Mermaid diagram
- The stack decisions above
- Planned repo layout
- EC2 setup steps
- Environment variable reference
- Build / run / ingest commands
- Alternatives appendix
- Risks and mitigations

**No source code, Dockerfiles, or Compose files are written in this phase.** They are produced in the implementation phase after this plan is approved.

---

## 13. Implementation Phases (next)

The following sequence will be followed once the plan is approved:

1. **Scaffolding**: create the repo layout, `pyproject.toml` / `requirements.txt`, `.env.example`.
2. **Storage adapters**: S3 client, DynamoDB client, Redis client.
3. **Ingestion pipeline**: Docling → Markdown → S3 → loader → chunker → OpenAI embeddings → Chroma + DynamoDB metadata.
4. **Retrieval layer**: Chroma client, BM25 index build, hybrid retriever with RRF, reranker.
5. **LangGraph agent**: state graph, prompts, tools, history persistence.
6. **Streamlit UI**: chat interface with streaming responses and session management.
7. **Containerization**: `Dockerfile.app`, `Dockerfile.ingest`, `docker-compose.yml`.
8. **EC2 infra**: `user-data.sh`, Nginx + Certbot config, SSM secrets wiring, IAM policy template.
9. **Observability**: healthchecks, structured logging, CloudWatch wiring, optional LangSmith.
10. **Tests & docs**: smoke tests, ingestion CLI docs, runbook for common ops.

Each phase will be verified end-to-end before moving on.
