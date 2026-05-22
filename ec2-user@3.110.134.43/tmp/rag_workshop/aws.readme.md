# AWS Setup Guide — Successful Ingestion to S3 + DynamoDB

This guide walks you through AWS setup so `python scripts/ingest.py` uploads to **S3**, saves metadata to **DynamoDB**, and indexes vectors in **Chroma** (local disk for now).

---

## How you know it's working

After ingest, logs must show **S3** and **DynamoDB**, not local:

| Good (AWS) | Bad (local only) |
|------------|------------------|
| `rag.storage.s3_store:upload_raw` | `rag.storage.local_store:upload_raw` |
| `Uploaded raw file to s3://...` | `Copied raw file to data/raw/...` |
| `rag.storage.dynamodb_store:save` | `rag.storage.local_metadata_store:save` |

Quick check:

```bash
aws s3 ls s3://YOUR_BUCKET/raw/ --recursive
aws dynamodb scan --table-name rag-doc-metadata --max-items 5
```

---

## Prerequisites on your Mac

```bash
brew install awscli
aws --version
```

Do **not** use the root account for CLI keys. Create an IAM user (e.g. `rag-dev`) with programmatic access.

---

## Step 1 — Configure AWS CLI

Run from any directory:

```bash
aws configure
```

| Prompt | Example |
|--------|---------|
| AWS Access Key ID | From IAM user `rag-dev` |
| AWS Secret Access Key | From IAM user |
| Default region name | `ap-south-1` |
| Default output format | `json` |

Verify:

```bash
aws sts get-caller-identity
```

You should see account `918623882640` and user `rag-dev` (or your IAM user).

---

## Step 2 — Create S3 bucket

1. AWS Console → **S3** → **Create bucket**
2. **Bucket name**: e.g. `sample-bucket-v1-1` (use hyphens; avoid dots if possible)
3. **Region**: `Asia Pacific (Mumbai) ap-south-1` — must match `AWS_REGION` in `.env`
4. Block public access: **On** (default)
5. Create bucket

Test access:

```bash
aws s3 ls s3://sample-bucket-v1.1/
```

If you get `AccessDenied`, go to Step 4 (IAM) before continuing.

---

## Step 3 — Create DynamoDB table

1. AWS Console → **DynamoDB** → **Create table**
2. **Table name**: `rag-doc-metadata`
3. **Partition key**: `doc_id` (String)
4. **Capacity**: On-demand
5. Create table

Test:

```bash
aws dynamodb describe-table --table-name rag-doc-metadata
```

---

## Step 4 — IAM policy for `rag-dev`

Attach a policy with at least these permissions (replace bucket name):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3ListBucket",
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::sample-bucket-v1.1"
    },
    {
      "Sid": "S3Objects",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::sample-bucket-v1.1/*"
    },
    {
      "Sid": "DynamoDB",
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:DescribeTable"
      ],
      "Resource": "arn:aws:dynamodb:ap-south-1:918623882640:table/rag-doc-metadata"
    }
  ]
}
```

**Console:** IAM → Users → `rag-dev` → Add permissions → Create inline policy → JSON → paste → Save.

**Test S3 again:**

```bash
aws s3 ls s3://sample-bucket-v1.1/
echo "test" > /tmp/rag-test.txt
aws s3 cp /tmp/rag-test.txt s3://sample-bucket-v1.1/rag-test.txt
aws s3 rm s3://sample-bucket-v1.1/rag-test.txt
```

All commands must succeed before running ingest.

---

## Step 5 — Project `.env` file

Edit `/Users/mac/Downloads/rag_workshop/.env` (repo root):

```env
AWS_REGION=ap-south-1
S3_BUCKET=YOUR_BUCKET_NAME
DYNAMODB_TABLE=rag-doc-metadata

OPENAI_API_KEY=sk-...
OPENAI_EMBED_MODEL=text-embedding-3-small

CHROMA_PERSIST_DIR=./data/chroma
CHROMA_COLLECTION=rag_documents

# Optional: local Redis for chat (not AWS)
REDIS_URL=redis://localhost:6379/0
```

**Rules:**

- `S3_BUCKET` must **not** be empty → enables S3 uploads
- `DYNAMODB_TABLE` must **not** be empty → enables DynamoDB metadata
- Region must match bucket and table region
- **Save the file** in your editor (Cmd+S). Unsaved `.env` changes are not read by Python.
- If the bucket name contains dots, use quotes: `S3_BUCKET="sample-bucket-v1.1"`

---

## Step 6 — Verify settings before ingest

From the **project root**:

```bash
cd /Users/mac/Downloads/rag_workshop
source .venv/bin/activate

python -c "
from dotenv import load_dotenv
from pathlib import Path
load_dotenv(Path('.env'))
from rag.config import get_settings
get_settings.cache_clear()
s = get_settings()
print('S3_BUCKET:', repr(s.s3_bucket))
print('DYNAMODB_TABLE:', repr(s.dynamodb_table))
print('use_cloud_storage:', s.use_cloud_storage)
print('use_dynamodb:', s.use_dynamodb)
"
```

Expected:

```
S3_BUCKET: 'your-bucket-name'
DYNAMODB_TABLE: 'rag-doc-metadata'
use_cloud_storage: True
use_dynamodb: True
```

If `use_cloud_storage` is `False`:

1. Open `.env` in the editor and confirm lines are **not** empty:
   ```env
   S3_BUCKET="sample-bucket-v1.1"
   DYNAMODB_TABLE=rag-doc-metadata
   ```
2. **Save** the file (Cmd+S).
3. Re-run the diagnostic script.

Also check on disk:

```bash
grep S3_BUCKET .env
```

You should see a bucket name after `=`, not `S3_BUCKET=` alone.

---

## Step 7 — Run ingestion

```bash
cd /Users/mac/Downloads/rag_workshop
source .venv/bin/activate

# Put PDFs/docs in mydocs/ or use docs/sample.md
python scripts/ingest.py --path mydocs --force
```

**Success logs look like:**

```
Uploaded raw file to s3://YOUR_BUCKET/raw/mujeeb_cv_6/Mujeeb_CV_6.pdf
Uploaded markdown to s3://YOUR_BUCKET/markdown/mujeeb_cv_6.md
Saved metadata for doc_id=mujeeb_cv_6
Upserted 10 chunks into Chroma
Done: ingested=1 skipped=0 failed=0
```

---

## Step 8 — Confirm artifacts

### S3

```bash
aws s3 ls s3://YOUR_BUCKET_NAME/raw/ --recursive
aws s3 ls s3://YOUR_BUCKET_NAME/markdown/ --recursive
```

Console: S3 → bucket → folders `raw/` and `markdown/`.

### DynamoDB

```bash
aws dynamodb get-item \
  --table-name rag-doc-metadata \
  --key '{"doc_id": {"S": "mujeeb_cv_6"}}'
```

Console: DynamoDB → Explore items → `doc_id`, `hash`, `chunk_count`, `s3_key`.

### Chroma (local)

```bash
ls -la data/chroma/
```

Vectors stay on disk until you deploy Chroma on EC2/ECS.

---

## Step 9 — Redis (optional, for chat UI)

Ingest does **not** require Redis. Chat (`streamlit run app/main.py`) uses Redis only if `REDIS_URL` is set.

**Local dev:**

```bash
docker run -d --name rag-redis -p 6379:6379 redis:7-alpine
```

```env
REDIS_URL=redis://localhost:6379/0
```

**AWS ElastiCache:** use only when the app runs in the **same VPC** as Redis (e.g. on EC2). Not reachable from a Mac without SSH tunnel.

Restart Streamlit after setting `REDIS_URL`:

```bash
streamlit run app/main.py
```

---

## Step 10 — Check chat history in Redis

Chat messages are stored as a Redis **list** per Streamlit session. Each key looks like:

```
rag:chat:<session_id>
```

Each list item is JSON: `{"role": "user"|"assistant", "content": "..."}`.

### 10.1 — Confirm Redis is running

```bash
docker ps | grep rag-redis
```

If the container is stopped:

```bash
docker start rag-redis
```

If you have not created it yet:

```bash
docker run -d --name rag-redis -p 6379:6379 redis:7-alpine
```

### 10.2 — Open `redis-cli`

**Via Docker (recommended):**

```bash
docker exec -it rag-redis redis-cli
```

**If Redis is installed on the Mac:**

```bash
redis-cli
```

### 10.3 — List all chat session keys

```redis
KEYS rag:chat:*
```

Example output:

```
1) "rag:chat:34f05f12-78c7-4be9-8612-52c30ae87cd2"
```

Copy the **full key** exactly as shown (only one `rag:chat:` prefix).

### 10.4 — Read messages for a session

Use the key from Step 10.3. **Do not** add `rag:chat:` again.

**Correct:**

```redis
LRANGE rag:chat:34f05f12-78c7-4be9-8612-52c30ae87cd2 0 -1
```

**Wrong (returns empty — key does not exist):**

```redis
LRANGE rag:chat:rag:chat:34f05f12-78c7-4be9-8612-52c30ae87cd2 0 -1
```

Example output:

```json
{"role": "user", "content": "What is on the CV?"}
{"role": "assistant", "content": "..."}
```

### 10.5 — One-liners from the Mac terminal (no interactive CLI)

List keys:

```bash
docker exec rag-redis redis-cli KEYS "rag:chat:*"
```

Read messages (paste your session key):

```bash
docker exec rag-redis redis-cli LRANGE "rag:chat:34f05f12-78c7-4be9-8612-52c30ae87cd2" 0 -1
```

### 10.6 — Find your Streamlit session ID

In the Streamlit UI caption you will see something like:

`Session: 34f05f12...`

The full UUID is the part after `rag:chat:` in Redis. Use the **complete** id from `KEYS rag:chat:*`, not a shortened version.

### 10.7 — Other useful Redis commands

| Command | What it does |
|---------|----------------|
| `LLEN rag:chat:<session_id>` | Number of messages in the session |
| `LRANGE rag:chat:<session_id> 0 -1` | All messages (oldest to newest) |
| `DEL rag:chat:<session_id>` | Delete one session’s history |
| `FLUSHDB` | **Deletes entire database 0** — avoid in production |

### 10.8 — If `KEYS` returns nothing

- No chat messages were sent yet after Redis was configured.
- `REDIS_URL` is empty in `.env` → app uses **local files** instead: `./data/sessions/<session_id>.json`
- Streamlit was started before `REDIS_URL` was set → stop and restart Streamlit.

Check local fallback:

```bash
ls -la data/sessions/
cat data/sessions/*.json
```

### 10.9 — Quick workflow (copy-paste)

```bash
# 1. List sessions
docker exec rag-redis redis-cli KEYS "rag:chat:*"

# 2. Replace SESSION_ID with the uuid from step 1 (not the full key twice)
docker exec rag-redis redis-cli LLEN "rag:chat:SESSION_ID"
docker exec rag-redis redis-cli LRANGE "rag:chat:SESSION_ID" 0 -1
```

---

## Troubleshooting

### Logs show `local_store` instead of `s3_store`

- `.env` not loaded: run ingest from repo root; confirm Step 6 shows `use_cloud_storage: True`
- `S3_BUCKET=` empty in `.env`
- Restart terminal after editing `.env`

### `AccessDenied` on S3

- Attach Step 4 policy to `rag-dev`
- Bucket name in policy must match `.env` exactly
- Bucket must be in `ap-south-1` if that is your region

### `ResourceNotFoundException` (DynamoDB)

- Create table `rag-doc-metadata` with partition key `doc_id` (String)

### `Skipping ... content unchanged` (no S3 upload)

- Run with `--force` to re-upload:

```bash
python scripts/ingest.py --path mydocs --force
```

### `ingested=1` but still no S3 objects

- Re-check logs for `s3_store` vs `local_store`
- Run Step 6 diagnostic script

### Bucket name with dots

Names like `sample-bucket-v1.1` work but can cause SSL issues with virtual-hosted URLs. Prefer `sample-bucket-v1-1`.

### Redis `LRANGE` returns empty but `KEYS` shows a session

- You likely duplicated the prefix, e.g. `rag:chat:rag:chat:...`. Use the exact key from `KEYS` once.
- Run `LLEN rag:chat:<session_id>` — if `0`, the key exists but has no messages yet.

---

## Checklist (print and tick off)

- [ ] IAM user `rag-dev` created (not root keys)
- [ ] `aws configure` done; `aws sts get-caller-identity` works
- [ ] S3 bucket created in `ap-south-1`
- [ ] DynamoDB table `rag-doc-metadata` created (`doc_id` String PK)
- [ ] IAM policy: `s3:ListBucket`, `s3:PutObject`, `s3:GetObject`, `dynamodb:GetItem`, `dynamodb:PutItem`
- [ ] `aws s3 ls s3://BUCKET/` works
- [ ] `.env` has `S3_BUCKET` and `DYNAMODB_TABLE` set
- [ ] Step 6 Python check: `use_cloud_storage: True`
- [ ] `python scripts/ingest.py --path mydocs --force` shows `s3_store` logs
- [ ] `aws s3 ls` shows `raw/` and `markdown/` objects
- [ ] DynamoDB has item for your `doc_id`
- [ ] Redis running; `KEYS rag:chat:*` shows sessions after chatting in Streamlit
- [ ] `LRANGE rag:chat:<session_id> 0 -1` shows user/assistant JSON messages

---

## What this project stores where

| Data | Service | Path / key |
|------|---------|------------|
| Original file | S3 | `raw/<doc_id>/<filename>` |
| Cleaned markdown | S3 | `markdown/<doc_id>.md` |
| Doc metadata | DynamoDB | PK `doc_id` |
| Embeddings | Chroma (local) | `./data/chroma/` |
| Chat history | Redis (optional) | `rag:chat:<session_id>` |

---

## Next steps after AWS ingest works

1. `streamlit run app/main.py` — ask questions about ingested docs
2. Deploy to EC2 with Docker Compose (see main `README.md`)
3. Point `REDIS_URL` to ElastiCache when the app runs on EC2
