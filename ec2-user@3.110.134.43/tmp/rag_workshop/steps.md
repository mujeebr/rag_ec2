# Deploy RAG Workshop on EC2 — Step-by-Step

Follow these steps **in order**. Do not skip ahead.

When done, you will open `http://YOUR-EC2-IP` in a browser, chat with your documents, and data will live in **S3**, **DynamoDB**, **ElastiCache (Redis)**, and **Chroma** on the server.

**Region used in examples:** `ap-south-1` (Mumbai). Use the same region everywhere.

**Your values (write them here as you go):**

| What | Your value |
|------|------------|
| S3 bucket name | e.g. `sample-bucket-v1.1` |
| DynamoDB table | `rag-doc-metadata` |
| EC2 public IP | |
| ElastiCache endpoint | |
| SSH key file | e.g. `my-key.pem` |

---

# PART A — AWS Console (on your laptop browser)

## Step 1 — Sign in to AWS

1. Open https://console.aws.amazon.com
2. Sign in (use an IAM user, not root, for daily work)

---

## Step 2 — Create S3 bucket (if you do not have one)

1. Search **S3** → **Create bucket**
2. **Bucket name:** `sample-bucket-v1.1` (or your name; write it in the table above)
3. **Region:** Asia Pacific (Mumbai) `ap-south-1`
4. Leave other defaults → **Create bucket**

---

## Step 3 — Create DynamoDB table (if you do not have one)

1. Search **DynamoDB** → **Create table**
2. **Table name:** `rag-doc-metadata`
3. **Partition key:** `doc_id` → type **String**
4. **Capacity:** On-demand
5. **Create table**

---

## Step 4 — Create security group for EC2

1. Search **EC2** → left menu **Security Groups** → **Create security group**
2. **Name:** `rag-ec2-sg`
3. **VPC:** default VPC (or your VPC)
4. **Inbound rules** — add these:

| Type | Port | Source |
|------|------|--------|
| SSH | 22 | My IP |
| HTTP | 80 | Anywhere (0.0.0.0/0) |

5. **Create security group**

---

## Step 5 — Create security group for Redis (ElastiCache)

1. **Create security group** again
2. **Name:** `rag-redis-sg`
3. **Same VPC** as Step 4
4. **Inbound rules** — add **one** rule:

| Type | Port | Source |
|------|------|--------|
| Custom TCP | 6379 | Security group → choose **rag-ec2-sg** |

5. **Create security group**

(Redis is **not** open to the internet — only your EC2 server can connect.)

---

## Step 6 — Create ElastiCache Redis cluster

1. Search **ElastiCache** → **Redis OSS caches** → **Create**
2. **Name:** `rag-redis`
3. **Engine:** Redis 7
4. **Node type:** `cache.t3.micro`
5. **Number of replicas:** 0 (cheapest) or 1
6. **Subnet group:** pick one in your VPC (create a subnet group if asked — use default VPC subnets)
7. **Security group:** select **rag-redis-sg**
8. **Create**
9. Wait until **Status** = **Available** (5–15 minutes)
10. Click the cluster → copy **Primary endpoint** (hostname only, no port in some views)

Example: `rag-redis.abc123.ng.0001.aps1.cache.amazonaws.com`

Write it in the table at the top. Your Redis URL will be:

```text
redis://PASTE-ENDPOINT-HERE:6379/0
```

---

## Step 7 — Create IAM role for the EC2 server

1. Search **IAM** → **Roles** → **Create role**
2. **Trusted entity:** AWS service → **EC2** → Next
3. **Permissions:** click **Create policy** → **JSON** tab
4. Paste this (change `sample-bucket-v1.1` and `918623882640` to your bucket and account ID):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::sample-bucket-v1.1"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::sample-bucket-v1.1/*"
    },
    {
      "Effect": "Allow",
      "Action": ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:DescribeTable"],
      "Resource": "arn:aws:dynamodb:ap-south-1:918623882640:table/rag-doc-metadata"
    },
    {
      "Effect": "Allow",
      "Action": ["ssm:GetParameter", "ssm:GetParameters"],
      "Resource": "arn:aws:ssm:ap-south-1:918623882640:parameter/rag/*"
    }
  ]
}
```

5. **Next** → name policy `rag-ec2-policy` → **Create policy**
6. Go back to role creation → refresh → attach **rag-ec2-policy** → Next
7. **Role name:** `rag-ec2-role` → **Create role**

---

## Step 8 — Save secrets in SSM Parameter Store

1. Search **Systems Manager** → **Parameter Store** → **Create parameter**
2. Create **four** parameters (one at a time):

| Name | Type | Value |
|------|------|--------|
| `/rag/openai-api-key` | SecureString | your OpenAI key `sk-...` |
| `/rag/redis-url` | SecureString | `redis://YOUR-ELASTICACHE-ENDPOINT:6379/0` |
| `/rag/s3-bucket` | String | `sample-bucket-v1.1` |
| `/rag/dynamodb-table` | String | `rag-doc-metadata` |

---

## Step 9 — Launch EC2 instance

1. Search **EC2** → **Instances** → **Launch instance**
2. Fill in:

| Field | Value |
|-------|--------|
| Name | `rag-workshop` |
| AMI | Amazon Linux 2023 |
| Instance type | `t3.large` |
| Key pair | Create new or select existing (.pem file — save it) |
| Network | default VPC, **public subnet** |
| Auto-assign public IP | Enable |
| Security group | Select existing → **rag-ec2-sg** |
| IAM instance profile | **rag-ec2-role** |
| Storage | 30 GiB gp3 (default is fine) |

3. **Launch instance**
4. Wait until **Instance state** = **Running**
5. Copy **Public IPv4 address** → write in table at top

3.110.134.43

---

## Step 10 — Add extra disk for Chroma (optional but recommended)

1. EC2 → **Volumes** → **Create volume** → 50 GiB gp3 → same **Availability Zone** as your instance
2. **Volumes** → select new volume → **Actions** → **Attach volume** → choose instance `rag-workshop` → device `/dev/xvdf`
3. You will format this disk in Step 15 on the server

---

# PART B — On the EC2 server (SSH terminal)

## Step 11 — Connect to EC2 from your Mac

Open Terminal on your Mac:

```bash
chmod 400 /path/to/your-key.pem
# /Users/mac/Downloads/new-rag.pem


# ssh -i /path/to/your-key.pem ec2-user@PASTE-EC2-PUBLIC-IP
ssh -i /Users/mac/Downloads/new-rag.pem ec2-user@3.110.134.43

```

Replace `PASTE-EC2-PUBLIC-IP` with the IP from Step 9.

You should see a prompt like `[ec2-user@ip-... ~]$`.

---

## Step 12 — Install Docker on EC2

Run these commands **on the EC2 server**:

```bash
sudo dnf update -y
sudo dnf install -y docker git
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user
```

Log out and back in so Docker group works:

```bash
exit
```

SSH in again (Step 11), then:

```bash
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -SL "https://github.com/docker/compose/releases/download/v2.32.4/docker-compose-linux-$(uname -m)" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
docker compose version
```

You should see a version number (not "command not found").

---

## Step 13 — Format and mount the extra disk (if you did Step 10)

Skip this step if you did **not** add a second volume.

```bash
sudo mkfs -t xfs /dev/xvdf
sudo mkdir -p /var/lib/rag
sudo mount /dev/xvdf /var/lib/rag
sudo chown -R ec2-user:ec2-user /var/lib/rag
echo '/dev/xvdf /var/lib/rag xfs defaults,nofail 0 2' | sudo tee -a /etc/fstab
sudo mkdir -p /var/lib/rag/chroma /var/lib/rag/app
```

If you skipped Step 10, run only:

```bash
sudo mkdir -p /var/lib/rag/chroma /var/lib/rag/app
sudo chown -R ec2-user:ec2-user /var/lib/rag
exit
```

---

## Step 14 — Copy project code to EC2

**Do not copy `.venv` or `data/`** — they are huge (PyTorch, Chroma). Docker installs packages on the server.

**On your Mac** (new terminal tab, **not** inside SSH), run:

```bash
rsync -avz --progress \
  -e "ssh -i /Users/mac/Downloads/new-rag.pem" \
  --exclude '.venv' \
  --exclude 'data' \
  --exclude '__pycache__' \
  --exclude '.git' \
  /Users/mac/Downloads/rag_workshop/ \
  ec2-user@PASTE-EC2-PUBLIC-IP:/tmp/rag_workshop/
```

**On EC2 first** (SSH) — delete the failed partial upload if you used `scp` before:

```bash
sudo rm -rf /tmp/rag_workshop
df -h
```

Then run `rsync` from your Mac. When rsync finishes:

```bash
sudo mkdir -p /opt/rag-workshop
sudo cp -r /tmp/rag_workshop/. /opt/rag-workshop/
sudo chown -R ec2-user:ec2-user /opt/rag-workshop
cd /opt/rag-workshop
```

---

## Step 15 — Create config file `infra/.env`

**On EC2:**

```bash
cd /opt/rag-workshop
cp infra/env.ec2.example infra/.env
nano infra/.env
```

Edit these lines (use your real values):

```env
OPENAI_API_KEY=sk-your-openai-key
AWS_REGION=ap-south-1
S3_BUCKET="sample-bucket-v1.1"
DYNAMODB_TABLE=rag-doc-metadata
REDIS_URL=redis://YOUR-ELASTICACHE-ENDPOINT:6379/0
CHROMA_HOST=chroma
CHROMA_PORT=8000
```

Save: `Ctrl+O`, Enter, `Ctrl+X`.

**Or** load from SSM (if Step 8 is done):

```bash
chmod +x infra/scripts/fetch-ssm-env.sh
AWS_REGION=ap-south-1 ./infra/scripts/fetch-ssm-env.sh /opt/rag-workshop/infra/.env
```

---

## Step 16 — Test Redis from EC2

**On EC2:**

```bash
sudo dnf install -y redis6
redis-cli -h YOUR-ELASTICACHE-ENDPOINT -p 6379 ping
```

Expected: `PONG`

If this fails, fix security groups (Step 4 and 5) before continuing.

---

## Step 17 — Start the application (Docker)

**On EC2:**

```bash
cd /opt/rag-workshop/infra
docker compose up -d --build
```

Wait several minutes for the first build.

Check status:

```bash
docker compose ps
```

All services (`chroma`, `app`, `nginx`) should show **Up**.

---

## Step 18 — Open the app in your browser

**On your Mac**, open:

```text
http://PASTE-EC2-PUBLIC-IP
```

You should see the RAG Workshop chat page.

If the page does not load:

- Check EC2 security group allows port **80** (Step 4)
- On EC2 run: `curl -I http://localhost` (should show `HTTP/1.1 200` or `307`)

---

# PART C — Upload documents and ingest

## Step 19 — Copy your documents to EC2

**On your Mac:**

```bash
scp -i /path/to/your-key.pem -r /Users/mac/Downloads/rag_workshop/mydocs ec2-user@PASTE-EC2-PUBLIC-IP:/opt/rag-workshop/mydocs
```

(Use your real folder path if `mydocs` is somewhere else.)

---

## Step 20 — Run ingestion on EC2

**On EC2:**

```bash
cd /opt/rag-workshop/infra
docker compose --profile ingest run --rm ingest -- --path /mydocs --force
```

Wait until it finishes. Look for:

- `Uploaded raw file to s3://...`
- `Saved metadata for doc_id=...`
- `Done: ingested=1` (or more)

**Not** `local_store` — that means S3 is not configured; go back to Step 15.

---

## Step 21 — Verify data in AWS

**On EC2** (IAM role gives AWS CLI access):

```bash
aws s3 ls s3://sample-bucket-v1.1/raw/ --recursive
aws s3 ls s3://sample-bucket-v1.1/markdown/ --recursive
aws dynamodb scan --table-name rag-doc-metadata --max-items 3
```

Or check in the AWS Console (S3 and DynamoDB).

---

## Step 22 — Test chat and Redis history

1. In browser: `http://PASTE-EC2-PUBLIC-IP`
2. Ask a question about your document (e.g. about the CV)
3. **On EC2**, check Redis:

```bash
redis-cli -h YOUR-ELASTICACHE-ENDPOINT -p 6379 KEYS "rag:chat:*"
```

Copy the full key from the output, then:

```bash
redis-cli -h YOUR-ELASTICACHE-ENDPOINT -p 6379 LRANGE "rag:chat:PASTE-FULL-SESSION-UUID" 0 -1
```

Use the key **exactly** as shown (only one `rag:chat:` at the start).

---

# You are done

Your stack is running:

| Piece | Where |
|-------|--------|
| Website | `http://EC2-PUBLIC-IP` |
| Files | S3 bucket |
| Metadata | DynamoDB |
| Vectors | Chroma on EC2 disk |
| Chat history | ElastiCache Redis |

---

# If something breaks

### "AccessDenied" on S3 or DynamoDB

- Fix IAM policy in Step 7 (bucket name and account ID)
- EC2 must have role **rag-ec2-role** attached (Step 9)

### Redis `PONG` fails on EC2

- ElastiCache and EC2 must be in the **same VPC**
- Security group **rag-redis-sg** must allow port 6379 from **rag-ec2-sg**

### Ingest says `local_store` instead of `s3_store`

- Open `infra/.env` on EC2 — `S3_BUCKET` must not be empty
- Save file and run Step 20 again with `--force`

### Chat gives empty / bad answers

- Run Step 20 again (ingestion)
- Check logs: `cd /opt/rag-workshop/infra && docker compose logs app`

### Browser cannot open EC2 IP

- Security group **rag-ec2-sg** must allow HTTP port 80
- Instance must have a **public IP**
- On EC2: `docker compose ps` — nginx must be **Up**

---

# Later: update the app

**On EC2** after you change code on your Mac and copy files again:

```bash
cd /opt/rag-workshop/infra
docker compose up -d --build
```

View logs:

```bash
docker compose logs -f app
```

---

# More detail

- Laptop setup (S3, DynamoDB, local Redis): [aws.readme.md](aws.readme.md)
- Docker files: `infra/` folder
