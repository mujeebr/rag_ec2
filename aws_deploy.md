# Deploy RAG Workshop on AWS — Complete Guide

This guide deploys the full stack: **S3**, **DynamoDB**, **ElastiCache (Redis)**, and **EC2 (Docker: Chroma + Streamlit + nginx)**.

**Region used in examples:** `ap-south-1` (Mumbai). Use **one region** for every resource.

**What runs where:**

| Component | Where it runs |
|-----------|----------------|
| Raw files + Markdown | **Amazon S3** |
| Document metadata | **Amazon DynamoDB** |
| Chat history | **Amazon ElastiCache (Redis)** |
| Vector search (Chroma) | **Docker on EC2** (not a separate AWS product) |
| Chat UI + LangGraph | **Docker on EC2** |
| Public website (port 80) | **nginx on EC2** |
| LLM + embeddings | **OpenAI API** (external; needs API key) |

---

## AWS services you must create (checklist)

Turn these on / create them in order:

| # | AWS service | Resource name (example) | Required? |
|---|-------------|-------------------------|-----------|
| 1 | **IAM** | User `rag-dev` (your laptop CLI) | Recommended |
| 2 | **S3** | Bucket e.g. `my-rag-bucket-2026` | **Yes** |
| 3 | **DynamoDB** | Table `rag-doc-metadata` | **Yes** |
| 4 | **VPC** | Default VPC (usually exists) | **Yes** (implicit) |
| 5 | **EC2 Security Group** | `rag-ec2-sg` | **Yes** |
| 6 | **ElastiCache Security Group** | `rag-redis-sg` | **Yes** |
| 7 | **ElastiCache** | Redis cluster `rag-redis` | **Yes** |
| 8 | **IAM** | Role `rag-ec2-role` + policy `rag-ec2-policy` | **Yes** |
| 9 | **EC2** | Instance `rag-workshop` | **Yes** |
| 10 | **Systems Manager Parameter Store** | `/rag/*` parameters | Optional (secrets) |
| 11 | **Elastic IP** | Attached to EC2 | Optional (stable URL) |

**You do NOT need** (for this project): ECS, EKS, Lambda, RDS, API Gateway, Amazon OpenSearch, managed Chroma, or a Redis container on EC2 (Redis is ElastiCache).

---

## Prerequisites (before AWS)

On your laptop:

- [ ] AWS account with billing enabled  
- [ ] [OpenAI API key](https://platform.openai.com/api-keys) with credits  
- [ ] AWS CLI installed: `brew install awscli` → `aws configure`  
- [ ] Project code at e.g. `/Users/mac/Downloads/rag_workshop`  
- [ ] SSH key pair (`.pem`) for EC2  
- [ ] Sample documents in `mydocs/` (PDF/DOCX)  

**Verify CLI:**

```bash
aws sts get-caller-identity
```

---

## Your deployment worksheet

Fill this in as you go:

| Item | Your value |
|------|------------|
| AWS account ID | |
| AWS region | `ap-south-1` |
| S3 bucket name | |
| DynamoDB table | `rag-doc-metadata` |
| EC2 instance ID | |
| EC2 public IP | |
| ElastiCache primary endpoint (hostname) | |
| Redis URL | `rediss://HOST:6379/0` or `redis://HOST:6379/0` |
| SSH key path | e.g. `~/Downloads/my-key.pem` |
| OpenAI API key | `sk-...` (keep private) |

---

# Phase 1 — AWS console setup

## Step 1 — IAM user for your laptop (recommended)

**Why:** Use a dedicated user instead of the root account for CLI and console access.

1. AWS Console → **IAM** → **Users** → **Create user**  
2. Name: `rag-dev`  
3. Attach policies (workshop shortcut) or custom policy limited to your bucket/table:
   - `AmazonS3FullAccess` + `AmazonDynamoDBFullAccess` (simplest for a lab)  
   - Or least-privilege policy scoped to your bucket ARN only  
4. **Security credentials** → **Create access key** → **CLI**  
5. On your Mac:

```bash
aws configure
# Region: ap-south-1
# Output: json

aws sts get-caller-identity
```

---

## Step 2 — Create S3 bucket

**Why:** Stores original uploads (`raw/`) and cleaned Markdown (`markdown/`) from ingestion.

1. **S3** → **Create bucket**  
2. **Bucket name:** globally unique, e.g. `my-rag-bucket-2026`  
3. **Region:** `ap-south-1`  
4. **Block all public access:** ON  
5. **Create bucket**

**Test:**

```bash
aws s3 ls s3://my-rag-bucket-2026/
```

---

## Step 3 — Create DynamoDB table

**Why:** Tracks each ingested document (`doc_id`, content hash, chunk count, S3 keys). Not used for vectors (that is Chroma).

1. **DynamoDB** → **Create table**  
2. **Table name:** `rag-doc-metadata`  
3. **Partition key:** `doc_id` (String)  
4. **Table settings:** On-demand  
5. **Create table**

**Test:**

```bash
aws dynamodb describe-table --table-name rag-doc-metadata --region ap-south-1
```

---

## Step 4 — Create security group for EC2 (`rag-ec2-sg`)

**Why:** A security group is a **firewall** on the instance. Without inbound rules, nobody can SSH or open the website.

1. **EC2** → **Security Groups** → **Create security group**  
2. **Name:** `rag-ec2-sg`  
3. **VPC:** default VPC  
4. **Inbound rules:**

| Type | Port | Source | Why |
|------|------|--------|-----|
| SSH | 22 | **My IP** | You SSH to administer the server |
| HTTP | 80 | **0.0.0.0/0** (IPv4) | Browser access to the chat UI |

**Important:** Add HTTP for **IPv4** `0.0.0.0/0`, not only IPv6 `::/0`, or many users cannot load the site.

5. **Outbound:** default (allow all outbound) is fine  
6. **Create**

---

## Step 5 — Create security group for Redis (`rag-redis-sg`)

**Why:** Redis must **not** be on the public internet. Only the EC2 app server should connect on port 6379.

1. **Create security group**  
2. **Name:** `rag-redis-sg`  
3. **Same VPC** as Step 4  
4. **Inbound rule (one only):**

| Type | Port | Source |
|------|------|--------|
| Custom TCP | 6379 | Security group → **rag-ec2-sg** |

5. **Create**

---

## Step 6 — Create ElastiCache Redis cluster

**Why:** Streamlit is stateless; **Redis** stores chat history per session (`rag:chat:{session_id}`).

1. **ElastiCache** → **Redis OSS caches** → **Create**  
2. Settings:

| Field | Value |
|-------|--------|
| Name | `rag-redis` |
| Engine | Redis 7 |
| Node type | `cache.t3.micro` |
| Replicas | 0 (cheapest) |
| Subnet group | Default VPC subnets |
| Security group | **rag-redis-sg** |
| Encryption in transit | Optional (if ON, use `rediss://` below) |

3. **Create** → wait until **Status** = **Available** (5–15 min)  
4. Open the cluster → copy **Primary endpoint** (hostname only)

**Build Redis URL:**

```text
# No TLS:
redis://your-endpoint.cache.amazonaws.com:6379/0

# TLS (common with encryption in transit):
rediss://your-endpoint.cache.amazonaws.com:6379/0
```

Save this in your worksheet.

---

## Step 7 — Create IAM policy and role for EC2

**Why:** The app on EC2 uploads to S3 and writes DynamoDB **without** putting AWS keys in git or `.env`. The instance gets credentials via an **instance profile**.

### 7a — Create policy

1. **IAM** → **Policies** → **Create policy** → **JSON**  
2. Paste from `infra/iam-ec2-role-policy.json` in the project, and replace:

   - `YOUR_BUCKET_NAME` → your S3 bucket name  
   - `YOUR_REGION` → `ap-south-1`  
   - `YOUR_ACCOUNT_ID` → from `aws sts get-caller-identity`  

Example policy snippet:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::my-rag-bucket-2026"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::my-rag-bucket-2026/*"
    },
    {
      "Effect": "Allow",
      "Action": ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:DescribeTable"],
      "Resource": "arn:aws:dynamodb:ap-south-1:123456789012:table/rag-doc-metadata"
    },
    {
      "Effect": "Allow",
      "Action": ["ssm:GetParameter", "ssm:GetParameters"],
      "Resource": "arn:aws:ssm:ap-south-1:123456789012:parameter/rag/*"
    }
  ]
}
```

3. **Name:** `rag-ec2-policy` → **Create policy**

### 7b — Create role and attach to EC2

1. **IAM** → **Roles** → **Create role**  
2. **Trusted entity:** AWS service → **EC2**  
3. **Permissions:** attach **rag-ec2-policy**  
4. **Role name:** `rag-ec2-role`  
5. **Create role**

---

## Step 8 — SSM Parameter Store (optional, for secrets)

**Why:** Avoid typing OpenAI keys on a shared screen; load into `infra/.env` on the server.

**Systems Manager** → **Parameter Store** → create:

| Name | Type | Value |
|------|------|--------|
| `/rag/openai-api-key` | SecureString | `sk-...` |
| `/rag/redis-url` | SecureString | `rediss://...` or `redis://...` |
| `/rag/s3-bucket` | String | your bucket name |
| `/rag/dynamodb-table` | String | `rag-doc-metadata` |

Skip this if you will edit `infra/.env` directly on EC2.

---

## Step 9 — Launch EC2 instance

**Why:** Hosts Docker containers for Chroma, Streamlit/LangGraph, and nginx.

1. **EC2** → **Instances** → **Launch instance**  

| Setting | Value |
|---------|--------|
| Name | `rag-workshop` |
| AMI | Amazon Linux 2023 |
| Instance type | `t3.large` (8 GB RAM) minimum |
| Key pair | Create new or select → download `.pem` |
| Network | Default VPC, **public subnet** |
| Auto-assign public IP | Enable |
| Security group | Select existing → **rag-ec2-sg** |
| IAM instance profile | **rag-ec2-role** |
| Storage | **30 GiB** gp3 minimum (50+ GiB recommended for Docker builds) |

2. **Launch instance**  
3. Wait until **Running**  
4. Copy **Public IPv4 address** → worksheet  

### Optional — Elastic IP

**EC2** → **Elastic IPs** → **Allocate** → **Associate** with `rag-workshop`.

**Why:** IP stays the same after stop/start (useful for demos).

### Optional — Extra EBS volume (50 GiB)

If Docker builds fail with “no space left on device”:

1. **EC2** → **Volumes** → Create 50 GiB gp3 in the **same AZ** as the instance  
2. **Attach** to `rag-workshop` as `/dev/xvdf`  
3. Format on the server in Phase 2, Step 3  

---

# Phase 2 — Set up the EC2 server

## Step 1 — SSH into EC2

On your Mac:

```bash
chmod 400 ~/Downloads/your-key.pem
ssh -i ~/Downloads/your-key.pem ec2-user@YOUR_EC2_PUBLIC_IP
```

---

## Step 2 — Install Docker and Docker Compose

On EC2:

```bash
sudo dnf update -y
sudo dnf install -y docker git
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user
exit
```

SSH in again, then:

```bash
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -SL "https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-$(uname -m)" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
docker compose version
```

---

## Step 3 — Mount extra disk (optional)

Skip if you did not add a second volume.

```bash
sudo mkfs -t xfs /dev/xvdf
sudo mkdir -p /var/lib/rag
sudo mount /dev/xvdf /var/lib/rag
sudo chown -R ec2-user:ec2-user /var/lib/rag
echo '/dev/xvdf /var/lib/rag xfs defaults,nofail 0 2' | sudo tee -a /etc/fstab
```

---

## Step 4 — Upload project to EC2

**On your Mac** (not inside SSH):

```bash
cd /path/to/rag_workshop

rsync -avz --progress \
  -e "ssh -i ~/Downloads/your-key.pem" \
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
cd /opt/rag-workshop
```

**Do not upload `.venv`** — it is huge. Docker installs dependencies during build.

---

## Step 5 — Create `infra/.env` on the server

```bash
cd /opt/rag-workshop
cp infra/env.ec2.example infra/.env
nano infra/.env
```

Set these (real values):

```env
OPENAI_API_KEY=sk-your-openai-key
AWS_REGION=ap-south-1
S3_BUCKET="my-rag-bucket-2026"
DYNAMODB_TABLE=rag-doc-metadata
REDIS_URL=rediss://your-elasticache-hostname:6379/0
CHROMA_HOST=chroma
CHROMA_PORT=8000
CHROMA_COLLECTION=rag_documents
```

Save: `Ctrl+O`, Enter, `Ctrl+X`.

**Or** with SSM (if Step 8 was done):

```bash
chmod +x infra/scripts/fetch-ssm-env.sh
AWS_REGION=ap-south-1 ./infra/scripts/fetch-ssm-env.sh /opt/rag-workshop/infra/.env
```

**Critical:** `chromadb==0.6.3` in `requirements-app.txt` must match `chromadb/chroma:0.6.3` in `docker-compose.yml` (avoids chat error `KeyError('_type')`).

---

## Step 6 — Test Redis from EC2

```bash
sudo dnf install -y redis6
redis6-cli -h YOUR-ELASTICACHE-HOSTNAME -p 6379 --tls ping
```

Expected: **`PONG`**

If this fails:

- EC2 and ElastiCache must be in the **same VPC**  
- `rag-redis-sg` must allow **6379** from **rag-ec2-sg**  
- Try without `--tls` if encryption in transit is disabled  

---

## Step 7 — Build and start Docker Compose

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
| `infra-nginx-1` | Public HTTP on port 80 |

If asked to recreate volume `infra_chroma_data`, answer **`N`** (keep data).

**Watch logs if needed:**

```bash
docker compose logs -f app
```

First build may take **10–20 minutes**.

---

## Step 8 — Verify HTTP

On EC2:

```bash
curl -I http://localhost
```

Expect `HTTP/1.1 200` or `307`.

On your laptop browser:

```text
http://YOUR_EC2_PUBLIC_IP
```

You should see **RAG Workshop Chat**.

---

# Phase 3 — Ingest documents and test the app

## Step 1 — Copy documents to EC2

**On Mac:**

```bash
scp -i ~/Downloads/your-key.pem -r /path/to/rag_workshop/mydocs \
  ec2-user@YOUR_EC2_PUBLIC_IP:/opt/rag-workshop/mydocs
```

---

## Step 2 — Run ingestion

**On EC2:**

```bash
cd /opt/rag-workshop/infra
docker compose --profile ingest run --rm ingest -- --path /mydocs --force
```

**Success signs in logs:**

- `Uploaded raw file to s3://...`
- `Saved metadata for doc_id=...`
- `Upserted N chunks into Chroma`

**Bad sign:** `local_store` → `S3_BUCKET` is empty in `infra/.env`.

---

## Step 3 — Verify AWS data

**On EC2** (uses instance IAM role):

```bash
aws s3 ls s3://my-rag-bucket-2026/raw/ --recursive
aws s3 ls s3://my-rag-bucket-2026/markdown/ --recursive
aws dynamodb scan --table-name rag-doc-metadata --max-items 5
```

Or check **S3** and **DynamoDB** in the AWS Console.

---

## Step 4 — Test chat

1. Browser → `http://YOUR_EC2_PUBLIC_IP`  
2. Ask a question about your ingested document  
3. Confirm you get a grounded answer (not “I don’t know” for content that is in the PDF)  

**Optional — Redis history:**

```bash
redis6-cli -h YOUR-ELASTICACHE-HOST -p 6379 --tls KEYS "rag:chat:*"
```

---

# Architecture diagram (after deploy)

```text
                    Internet
                        |
                        v
                 [ EC2 : nginx :80 ]
                        |
                        v
                 [ EC2 : Streamlit app ]
                    /    |    \
                   /     |     \
                  v      v      v
            [Chroma]  [Redis]  [OpenAI API]
           on EC2    ElastiCache   (external)
              |          |
              |          |
         [ S3 bucket ] [ DynamoDB ]
```

---

# Updating the app after code changes

**On Mac:** sync code again with `rsync` (Phase 2, Step 4).

**On EC2:**

```bash
cd /opt/rag-workshop/infra
docker compose build app
printf 'N\n' | docker compose up -d --no-deps app
```

---

# Troubleshooting

| Problem | Fix |
|---------|-----|
| Browser cannot open EC2 IP | Add HTTP **IPv4** `0.0.0.0/0` on port 80 to `rag-ec2-sg` |
| `KeyError('_type')` in chat | Pin `chromadb==0.6.3` in `requirements-app.txt`; `docker compose build app` |
| Redis `PONG` fails | Fix security groups; same VPC; correct `rediss://` vs `redis://` |
| `AccessDenied` on S3/DynamoDB | EC2 must have **rag-ec2-role**; fix policy ARNs |
| Ingest uses `local_store` | Set `S3_BUCKET` in `infra/.env` |
| Docker “no space left on device” | Use 50+ GiB disk; `docker system prune` (careful) |
| Empty answers | Run ingestion; `docker compose logs app` |
| Volume recreate prompt | Answer **N** unless you want to wipe Chroma |

---

# Estimated monthly cost (rough, ap-south-1)

| Service | Approx. |
|---------|---------|
| EC2 `t3.large` (24/7) | Largest line item |
| ElastiCache `cache.t3.micro` | Moderate |
| S3 + DynamoDB (small workshop) | Low |
| OpenAI API | Depends on usage |
| Data transfer | Low for small classes |

**Stop instances and delete ElastiCache when not in use** to avoid charges.

---

# Tear down (delete everything)

Delete in this order to avoid dependency errors:

1. Terminate **EC2** instance `rag-workshop`  
2. Delete unattached **EBS volumes** and release **Elastic IP**  
3. Delete **ElastiCache** cluster `rag-redis`  
4. Empty and delete **S3** bucket  
5. Delete **DynamoDB** table `rag-doc-metadata`  
6. Delete **SSM** parameters under `/rag/`  
7. Delete security groups **rag-redis-sg**, then **rag-ec2-sg**  
8. Delete IAM role **rag-ec2-role** and policy **rag-ec2-policy**  

---

# Quick reference — project paths on EC2

| Path | What |
|------|------|
| `/opt/rag-workshop` | Application code |
| `/opt/rag-workshop/infra/.env` | Secrets and config (never commit) |
| `/opt/rag-workshop/infra` | Run all `docker compose` commands here |
| `/opt/rag-workshop/mydocs` | Documents to ingest |

---

# Related docs in this repo

| File | Use for |
|------|---------|
| [steps.md](steps.md) | Short numbered checklist |
| [aws.readme.md](aws.readme.md) | S3/DynamoDB/IAM from laptop |
| [workshop_live.md](workshop_live.md) | Live class: build files + deploy |

---

*End of aws_deploy.md*
