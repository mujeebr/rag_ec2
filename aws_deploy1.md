# Deploy RAG Workshop on AWS — Version 1 (field-tested)

This guide is an improved, step-by-step deploy path based on real workshop issues (outbound security groups, Redis TLS, ElastiCache security groups, `t3.micro` slowness, and browser access). Follow **in order**.

**Original guide:** [aws_deploy.md](aws_deploy.md)  
**Short checklist:** [steps.md](steps.md)

**Region in examples:** `ap-south-1` (Mumbai). Use **one region** everywhere.

---

## What you are building

| Component | AWS / runtime | Purpose |
|-----------|---------------|---------|
| **S3** | Bucket | Stores raw uploads and Markdown from ingestion |
| **DynamoDB** | Table `rag-doc-metadata` | Tracks each document (`doc_id`, hash, chunk count) |
| **ElastiCache Redis** | Serverless or node cluster | Chat history per browser session |
| **EC2 + Docker** | Chroma, Streamlit, nginx | Vectors + UI; public HTTP on port 80 |
| **OpenAI API** | External | Embeddings (ingest) + chat (query) |

**You do not need:** ECS, EKS, Lambda, RDS, a Redis container on EC2, or managed Chroma in AWS.

---

## Deployment worksheet (fill as you go)

| Item | Your value |
|------|------------|
| AWS account ID | |
| Region | `ap-south-1` |
| S3 bucket | |
| DynamoDB table | `rag-doc-metadata` |
| EC2 public IP | |
| EC2 instance type | e.g. `t3.small` or `t3.large` |
| ElastiCache hostname (no port) | e.g. `rag-redis-xxxxx.serverless.aps1.cache.amazonaws.com` |
| Redis URL | `rediss://HOST:6379/0` |
| SSH key | e.g. `~/Downloads/ec2-p.pem` |
| OpenAI API key | `sk-...` (private) |

---

## Prerequisites (laptop)

**Purpose:** Confirm you can use AWS and have code/docs before creating billable resources.

- [ ] AWS account with billing enabled  
- [ ] [OpenAI API key](https://platform.openai.com/api-keys) with credits  
- [ ] AWS CLI: `brew install awscli` → `aws configure` (region `ap-south-1`)  
- [ ] Project at e.g. `/Users/mac/Downloads/rag_workshop`  
- [ ] SSH key pair (`.pem`) for EC2  
- [ ] Sample PDFs in `mydocs/`  

```bash
aws sts get-caller-identity
```

---

# Phase 1 — AWS Console

## Step 1 — IAM user for your laptop (recommended)

**Purpose:** Avoid using the root account for CLI and console. Your laptop runs `aws s3`, `rsync`, and `scp`.

1. **IAM** → **Users** → **Create user** → name `rag-dev`  
2. Attach scoped policy or (lab shortcut) `AmazonS3FullAccess` + `AmazonDynamoDBFullAccess`  
3. **Security credentials** → **Create access key** → **CLI**  
4. On Mac:

```bash
aws configure
# Region: ap-south-1
# Output: json
aws sts get-caller-identity
```

**Common issue:** `AccessDenied` on `aws s3 ls` → IAM user needs `s3:ListBucket` on your bucket ARN.

---

## Step 2 — S3 bucket

**Purpose:** Ingestion uploads originals to `raw/` and cleaned text to `markdown/`.

1. **S3** → **Create bucket**  
2. **Name:** globally unique (e.g. `my-rag-bucket-2026`)  
3. **Region:** `ap-south-1`  
4. **Block all public access:** ON  
5. **Create bucket**

**Test (Mac):**

```bash
aws s3 ls s3://YOUR-BUCKET-NAME/
```

---

## Step 3 — DynamoDB table

**Purpose:** Metadata per document (not vectors — those live in Chroma on EC2).

1. **DynamoDB** → **Create table**  
2. **Name:** `rag-doc-metadata`  
3. **Partition key:** `doc_id` (String)  
4. **Capacity:** On-demand  
5. **Create**

**Test (Mac):**

```bash
aws dynamodb describe-table --table-name rag-doc-metadata --region ap-south-1
```

---

## Step 4 — Security group for EC2 (`rag-ec2-sg`)

**Purpose:** Firewall for the app server — who can SSH, open the website, and **whether the instance can reach the internet** (critical).

1. **EC2** → **Security Groups** → **Create security group**  
2. **Name:** `rag-ec2-sg`  
3. **VPC:** default VPC (same VPC for all workshop resources)

### Inbound rules

| Type | Port | Source | Purpose |
|------|------|--------|---------|
| SSH | 22 | **My IP** | You administer the server from your laptop |
| HTTP | 80 | **0.0.0.0/0** (IPv4) | Browser opens the chat UI |

Use **IPv4** `0.0.0.0/0` for HTTP, not only IPv6 `::/0`.

### Outbound rules (do not skip)

**Purpose:** EC2 must download packages (`dnf`, Docker, pip), call OpenAI, S3, and DynamoDB. Restrictive outbound rules caused `curl` and `dnf` to **time out on the server** while SSH still worked.

| Type | Port | Destination | Purpose |
|------|------|-------------|---------|
| **All traffic** | All | **0.0.0.0/0** | HTTPS (443), HTTP (80), DNS, AWS APIs |

**Wrong outbound (causes hangs):**

- Only TCP 80 → internet (blocks HTTPS / `dnf` / Docker Hub)  
- Only TCP 22 → your IP (does not help package downloads)

4. **Create security group**

---

## Step 5 — Security group for Redis (`rag-redis-sg`)

**Purpose:** Redis must **not** be reachable from the public internet. Only EC2 (same security group attachment) may use port 6379.

1. **Create security group**  
2. **Name:** `rag-redis-sg`  
3. **Same VPC** as Step 4  
4. **Inbound (one rule only):**

| Type | Port | Source | Purpose |
|------|------|--------|---------|
| Custom TCP | 6379 | Security group **`rag-ec2-sg`** | Only the app server connects |

5. **Create**

**No outbound changes needed** on this group for normal use.

---

## Step 6 — ElastiCache Redis

**Purpose:** Streamlit is stateless; Redis stores chat messages per session (`rag:chat:{session_id}`).

### Option A — Serverless (what many workshops use now)

1. **ElastiCache** → create **Serverless** or **Redis OSS** cache  
2. **Name:** `rag-redis`  
3. **VPC:** same as EC2 (default VPC)  
4. **Security group:** **`rag-redis-sg`** — **not `default`**  
5. **Encryption in transit:** often **Enabled** → use `rediss://` in `.env`  
6. Wait until **Status = Available** (not **Modifying**)  
7. Copy **endpoint hostname** only (example shape):

```text
rag-redis-8p278y.serverless.aps1.cache.amazonaws.com
```

### Option B — Node-based cluster

| Field | Value |
|-------|--------|
| Node type | `cache.t3.micro` |
| Security group | **rag-redis-sg** |
| Subnet group | Default VPC subnets |

### Build `REDIS_URL` for `infra/.env`

| Encryption in transit | URL format |
|----------------------|------------|
| Enabled (common on Serverless) | `rediss://HOSTNAME:6379/0` |
| Disabled | `redis://HOSTNAME:6379/0` |

**Rules:**

- Include scheme: `rediss://` or `redis://`  
- `/0` is database index **zero** — not the letter `o`  
- Do **not** put the port inside `-h` for `redis6-cli`; use `-p 6379` separately  

Example:

```env
REDIS_URL=rediss://rag-redis-8p278y.serverless.aps1.cache.amazonaws.com:6379/0
```

### After creation — verify security group

**Purpose:** A common failure mode is Redis using the **`default`** security group, so port 6379 from EC2 is blocked and `redis6-cli` **hangs**.

1. Open the cache in console  
2. **Modify** → **Manage security groups**  
3. **Uncheck** `default`  
4. **Check** **`rag-redis-sg`** only  
5. Save → wait until **Available**

Write hostname and full `REDIS_URL` in your worksheet.

---

## Step 7 — IAM role for EC2 (`rag-ec2-role`)

**Purpose:** Ingestion and the app call S3/DynamoDB **without** storing AWS access keys in git or `.env`. The instance uses an **instance profile**.

### 7a — Policy

1. **IAM** → **Policies** → **Create policy** → **JSON**  
2. Start from `infra/iam-ec2-role-policy.json` in the repo  
3. Replace `YOUR_BUCKET_NAME`, `YOUR_REGION`, `YOUR_ACCOUNT_ID`  
4. **Name:** `rag-ec2-policy` → **Create**

### 7b — Role

1. **IAM** → **Roles** → **Create role**  
2. **Trusted entity:** EC2  
3. Attach **rag-ec2-policy**  
4. **Name:** `rag-ec2-role`  
5. **Create role**

---

## Step 8 — SSM Parameter Store (optional)

**Purpose:** Load secrets into `infra/.env` without typing keys on a shared screen.

| Parameter | Type | Value |
|-----------|------|--------|
| `/rag/openai-api-key` | SecureString | `sk-...` |
| `/rag/redis-url` | SecureString | full `rediss://...` |
| `/rag/s3-bucket` | String | bucket name |
| `/rag/dynamodb-table` | String | `rag-doc-metadata` |

Skip if you edit `infra/.env` directly on EC2.

---

## Step 9 — Launch EC2

**Purpose:** Host Docker: Chroma (vectors), Streamlit + LangGraph (chat), nginx (public port 80).

| Setting | Recommended | Purpose |
|---------|-------------|---------|
| Name | `rag-workshop` | Identify instance |
| AMI | **Amazon Linux 2023** | Matches `dnf` commands in this guide |
| Instance type | **`t3.small` minimum**, **`t3.large` ideal** | **`t3.micro` often freezes** during Docker build/ingest (1 GB RAM, CPU credits) |
| Key pair | Your `.pem` | SSH access |
| Network | **Default VPC**, **public subnet** | Internet + public IP |
| Auto-assign public IP | **Enable** | Browser + outbound internet |
| Security group | **`rag-ec2-sg` only** | Avoid extra groups with restrictive rules |
| IAM instance profile | **`rag-ec2-role`** | S3/DynamoDB from containers |
| Storage | **30 GiB gp3 minimum**, **50+ GiB** if ingest build is tight | Docker images + layers |

1. **Launch** → wait **Running**  
2. Copy **Public IPv4** to worksheet  

### Routing check (if internet fails later)

**Purpose:** Outbound traffic needs a route to an Internet Gateway.

1. Instance → **Networking** → **Subnet** → **Route table**  
2. Must include: `0.0.0.0/0` → `igw-xxxxxxxx`  

Default VPC subnets usually satisfy this.

### Optional — Elastic IP

**Purpose:** Same public IP after stop/start (demos).

**EC2** → **Elastic IPs** → **Allocate** → **Associate** with `rag-workshop`.

---

# Phase 2 — EC2 server setup

## Step 10 — SSH into EC2

**Purpose:** Run all server commands on the instance.

**On Mac:**

```bash
chmod 400 ~/Downloads/ec2-p.pem
ssh -i ~/Downloads/ec2-p.pem ec2-user@YOUR_EC2_PUBLIC_IP
```

**If SSH times out:**

1. **EC2** → instance → **Security** → **`rag-ec2-sg`**  
2. Inbound: **SSH 22** from **My IP** (refresh if your home IP changed)  
3. Instance **Running**, correct **Public IPv4**

Prompt must look like: `[ec2-user@ip-172-31-xx-xx ~]$`

---

## Step 11 — Prove internet works **on EC2** (not your Mac)

**Purpose:** Many issues looked like “no internet” because `curl` was run on the **laptop** while the server was still blocked.

**On EC2 SSH session:**

```bash
curl -4 -I --max-time 15 https://amazonlinux.com
```

| Result | Next step |
|--------|-----------|
| `HTTP/2 301` or `200` | Continue to Step 12 |
| `Connection timed out` | Fix **`rag-ec2-sg` outbound**: **All traffic → 0.0.0.0/0** (Phase 1 Step 4), wait 30s, retry |

**Do not** rely on `curl` from your Mac for this check.

---

## Step 12 — Install Docker and Compose

**Purpose:** Run Chroma, app, nginx, and one-off ingest containers.

**Skip `sudo dnf update -y`** — it is slow and unnecessary for the workshop.

**On EC2:**

```bash
sudo dnf install -y docker git
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user
exit
```

SSH in again:

```bash
ssh -i ~/Downloads/ec2-p.pem ec2-user@YOUR_EC2_PUBLIC_IP

sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -SL "https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-$(uname -m)" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
docker compose version
```

---

## Step 13 — Upload project to EC2

**Purpose:** Copy application code; Docker builds dependencies inside images (do not sync `.venv`).

**On Mac:**

```bash
cd /Users/mac/Downloads/rag_workshop

rsync -avz --progress \
  -e "ssh -i ~/Downloads/ec2-p.pem" \
  --exclude '.venv' \
  --exclude 'data' \
  --exclude '__pycache__' \
  --exclude '.git' \
  --exclude '.env' \
  --exclude 'tests' \
  ./ ec2-user@YOUR_EC2_PUBLIC_IP:/tmp/rag_workshop/
```

**On EC2:**

```bash
sudo mkdir -p /opt/rag-workshop
sudo cp -r /tmp/rag_workshop/. /opt/rag-workshop/
sudo chown -R ec2-user:ec2-user /opt/rag-workshop
```

---

## Step 14 — Create `infra/.env` on EC2

**Purpose:** Configure OpenAI, AWS resource names, Redis, and Chroma for containers.

```bash
cd /opt/rag-workshop
cp infra/env.ec2.example infra/.env
nano infra/.env
```

**Required values:**

```env
OPENAI_API_KEY=sk-your-key-here
AWS_REGION=ap-south-1
S3_BUCKET=my-rag-bucket-2026
DYNAMODB_TABLE=rag-doc-metadata
REDIS_URL=rediss://YOUR-ELASTICACHE-HOSTNAME:6379/0
CHROMA_HOST=chroma
CHROMA_PORT=8000
CHROMA_COLLECTION=rag_documents
```

**Purpose of each:**

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` | Embeddings + chat |
| `S3_BUCKET` | Without this, ingest falls back to `local_store` |
| `DYNAMODB_TABLE` | Document metadata rows |
| `REDIS_URL` | Chat history; must include `rediss://` if TLS enabled |
| `CHROMA_HOST` / `CHROMA_PORT` | App talks to Chroma container name on Docker network |

**Critical version pin:** `chromadb==0.6.3` in requirements must match `chromadb/chroma:0.6.3` in `docker-compose.yml` (avoids `KeyError('_type')` in chat).

Optional SSM load:

```bash
chmod +x infra/scripts/fetch-ssm-env.sh
AWS_REGION=ap-south-1 ./infra/scripts/fetch-ssm-env.sh /opt/rag-workshop/infra/.env
```

---

## Step 15 — Test Redis from EC2

**Purpose:** Confirm security groups and `REDIS_URL` before starting the app.

**Wait** until ElastiCache status is **Available** (not **Modifying**).

```bash
sudo dnf install -y redis6
```

**With encryption in transit (Serverless / typical):**

```bash
redis6-cli -h YOUR-ELASTICACHE-HOSTNAME -p 6379 --tls --insecure ping
```

Expected: **`PONG`**

**Wrong commands (hang or fail):**

```bash
# Missing --tls when encryption is ON → hangs
redis6-cli -h HOST -p 6379 ping

# Wrong REDIS_URL in .env (no scheme)
REDIS_URL=hostname:6379/0
```

**If `PONG` fails:**

| Check | Purpose |
|-------|---------|
| Cache SG = **`rag-redis-sg`**, not `default` | Allows 6379 from EC2 |
| `rag-redis-sg` inbound 6379 from **`rag-ec2-sg`** | Network path |
| EC2 attached to **`rag-ec2-sg`** | Source SG matches |
| Same **VPC** for EC2 and ElastiCache | Private connectivity |

---

## Step 16 — Build and start the app stack

**Purpose:** Run Chroma, Streamlit/LangGraph, and nginx on port 80.

```bash
cd /opt/rag-workshop/infra
docker compose build app
docker compose up -d
docker compose ps
```

All three should be **Up**:

| Container | Purpose |
|-----------|---------|
| `infra-chroma-1` | Vector database |
| `infra-app-1` | Streamlit + LangGraph |
| `infra-nginx-1` | Public HTTP :80 → Streamlit :8501 |

If prompted to recreate volume `infra_chroma_data`, answer **`N`** (keep vectors).

**Timing:** First `docker compose build app` often **10–25 minutes** on small instances.

```bash
docker compose logs -f app
```

---

## Step 17 — Verify HTTP (EC2, then laptop)

**Purpose:** Confirm nginx and Streamlit respond before opening the browser.

**On EC2:**

```bash
curl -I http://localhost
```

Expect `HTTP/1.1 200` (or `307`).

**On Mac (tests port 80 from internet):**

```bash
curl -I --max-time 10 http://YOUR_EC2_PUBLIC_IP/
```

| Mac `curl` | Browser |
|------------|---------|
| Times out | Add **HTTP 80** inbound `0.0.0.0/0` on **`rag-ec2-sg`** |
| `200` quickly | Open `http://YOUR_EC2_PUBLIC_IP/` (use **http**, not https) |

**If EC2 localhost works but Mac times out:** inbound port 80 missing on `rag-ec2-sg`.

**If page loads forever:** instance may be busy ingesting/building; check CPU in EC2 **Monitoring** tab.

---

# Phase 3 — Ingest documents and test chat

## Step 18 — Copy PDFs to EC2

**Purpose:** Ingest container reads `/mydocs` mounted from `/opt/rag-workshop/mydocs`.

**On Mac:**

```bash
scp -i ~/Downloads/ec2-p.pem -r /Users/mac/Downloads/rag_workshop/mydocs \
  ec2-user@YOUR_EC2_PUBLIC_IP:/opt/rag-workshop/mydocs
```

**On EC2:**

```bash
ls /opt/rag-workshop/mydocs
```

---

## Step 19 — Run ingestion

**Purpose:** Docling → S3 + DynamoDB → embeddings → Chroma (required before grounded answers).

**Prerequisites:**

- `infra-chroma-1` **Up** (`docker compose ps`)  
- `infra/.env` has `S3_BUCKET`, `OPENAI_API_KEY`  
- **One SSH session** during build on small instances (avoid many SSH connects while CPU is 100%)

```bash
cd /opt/rag-workshop/infra
docker compose --profile ingest run --rm ingest -- --path /mydocs --force
```

**What you will see:**

1. **Docker build** `pip install` (step 5/7) — may show **0 B/s** for long periods — **normal** on `t3.micro` / `t3.small`  
2. Then ingest logs: `Uploaded raw file to s3://...`, `Upserted N chunks into Chroma`  
3. End: `Done: ingested=N skipped=0 failed=0`

**Timing (rough):**

| Instance | First ingest build + run |
|----------|---------------------------|
| `t3.micro` | 30–60+ min; SSH/browser may freeze |
| `t3.small` | 20–40 min |
| `t3.large` | 10–20 min |

**Success signs:**

- `Uploaded raw file to s3://...`  
- `Saved metadata for doc_id=...`  
- `Upserted N chunks into Chroma`

**Bad signs:**

| Log | Fix |
|-----|-----|
| `local_store` | Set `S3_BUCKET` in `infra/.env` |
| `Killed` / exit 137 | Instance too small — use `t3.small`+ |
| Cannot connect to Chroma | `docker compose up -d chroma` first |

Second ingest run is faster (image cached).

---

## Step 20 — Verify AWS data

**Purpose:** Confirm ingestion wrote to S3 and DynamoDB (uses EC2 IAM role).

```bash
aws s3 ls s3://YOUR-BUCKET/raw/ --recursive
aws s3 ls s3://YOUR-BUCKET/markdown/ --recursive
aws dynamodb scan --table-name rag-doc-metadata --max-items 5
```

---

## Step 21 — Test chat in browser

**Purpose:** End-to-end RAG — retrieve chunks from Chroma and answer with OpenAI.

1. Open `http://YOUR_EC2_PUBLIC_IP/`  
2. Ask a question **about text in your PDF**  
3. You should get a grounded answer (not generic “I don’t know” for content that was ingested)

**Optional — Redis session keys:**

```bash
redis6-cli -h YOUR-HOST -p 6379 --tls --insecure KEYS "rag:chat:*"
```

---

# Architecture (after deploy)

```text
                    Internet
                        |
                        v
                 [ EC2 : nginx :80 ]
                        |
                        v
                 [ EC2 : Streamlit app ]
                    /    |    \
                   v      v      v
            [Chroma]  [Redis]  [OpenAI API]
           on EC2    ElastiCache   (external)
              |          |
              v          v
         [ S3 bucket ] [ DynamoDB ]
```

**nginx purpose:** Listens on port 80 publicly; reverse-proxies to Streamlit on 8501 inside Docker.

---

# Troubleshooting (issues from v0 guide)

| Problem | Cause | Fix |
|---------|--------|-----|
| `dnf` / `curl https://` timeout **on EC2** | Outbound SG only allowed port 80 or 22 | **`rag-ec2-sg` outbound: All traffic → 0.0.0.0/0** |
| `curl` works on Mac but not EC2 | Tested wrong machine | Run `curl` **inside SSH** |
| `dnf update` stuck at 0 B/s | Slow + unnecessary | **Skip** `dnf update`; use `dnf install docker git` only |
| SSH works, no internet on EC2 | Outbound or subnet routing | Outbound all + route `0.0.0.0/0` → IGW |
| `redis6-cli ping` hangs | Wrong SG on cache or no TLS | Attach **`rag-redis-sg`**; use **`--tls --insecure`** |
| `REDIS_URL=host:6379/0` | Missing scheme | Use **`rediss://host:6379/0`** |
| Browser `http://IP/` never loads | No HTTP inbound | **Port 80** from `0.0.0.0/0` on `rag-ec2-sg` |
| EC2 `curl localhost` OK, Mac browser not | Inbound 80 only | Same HTTP rule; test `curl -I http://IP` from Mac |
| Docker build / ingest “frozen” | `t3.micro` CPU credits | Wait or resize to **`t3.small`+**; one SSH session |
| Second SSH hangs during ingest | Instance overloaded | Normal under load; wait for first terminal |
| `KeyError('_type')` in chat | Chroma client/server mismatch | `chromadb==0.6.3` + image `chromadb/chroma:0.6.3` |
| Ingest `local_store` | Empty `S3_BUCKET` | Set bucket in `infra/.env` |
| `AccessDenied` S3 on EC2 | No instance profile | Attach **`rag-ec2-role`** |

---

# Updating code after changes

**On Mac:** `rsync` again (Phase 2 Step 13).

**On EC2:**

```bash
cd /opt/rag-workshop/infra
docker compose build app
printf 'N\n' | docker compose up -d --no-deps app
```

---

# Tear down (save cost)

Delete in order:

1. Terminate EC2 `rag-workshop`  
2. Delete unattached EBS volumes; release Elastic IP  
3. Delete ElastiCache `rag-redis`  
4. Empty and delete S3 bucket  
5. Delete DynamoDB table `rag-doc-metadata`  
6. Delete SSM `/rag/*` parameters  
7. Delete **`rag-redis-sg`**, then **`rag-ec2-sg`**  
8. Delete IAM role **`rag-ec2-role`** and policy **`rag-ec2-policy`**

---

# Quick reference — EC2 paths

| Path | Purpose |
|------|---------|
| `/opt/rag-workshop` | Application root |
| `/opt/rag-workshop/infra` | All `docker compose` commands |
| `/opt/rag-workshop/infra/.env` | Secrets (never commit) |
| `/opt/rag-workshop/mydocs` | PDFs for ingest |

---

# Related docs

| File | Use for |
|------|---------|
| [aws_deploy.md](aws_deploy.md) | Original full guide |
| [steps.md](steps.md) | Short checklist |
| [workshop_live.md](workshop_live.md) | Live class file-by-file |
| [aws.readme.md](aws.readme.md) | S3/DynamoDB from laptop |

---

*End of aws_deploy1.md — Version 1 (field-tested)*
