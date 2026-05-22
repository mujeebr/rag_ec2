#!/bin/bash
# Build infra/.env from SSM Parameter Store (run on EC2).
set -euo pipefail

REGION="${AWS_REGION:-ap-south-1}"
OUT="${1:-/opt/rag-workshop/infra/.env}"
TEMPLATE="${2:-/opt/rag-workshop/infra/env.ec2.example}"

get_param() {
  aws ssm get-parameter --name "$1" --with-decryption --region "$REGION" \
    --query 'Parameter.Value' --output text 2>/dev/null || true
}

OPENAI_KEY="$(get_param /rag/openai-api-key)"
REDIS_URL="$(get_param /rag/redis-url)"
S3_BUCKET="$(get_param /rag/s3-bucket)"
DYNAMODB_TABLE="$(get_param /rag/dynamodb-table)"

cp "$TEMPLATE" "$OUT"

if [[ -n "$OPENAI_KEY" && "$OPENAI_KEY" != "None" ]]; then
  sed -i "s|^OPENAI_API_KEY=.*|OPENAI_API_KEY=${OPENAI_KEY}|" "$OUT"
fi
if [[ -n "$REDIS_URL" && "$REDIS_URL" != "None" ]]; then
  sed -i "s|^REDIS_URL=.*|REDIS_URL=${REDIS_URL}|" "$OUT"
fi
if [[ -n "$S3_BUCKET" && "$S3_BUCKET" != "None" ]]; then
  sed -i "s|^S3_BUCKET=.*|S3_BUCKET=\"${S3_BUCKET}\"|" "$OUT"
fi
if [[ -n "$DYNAMODB_TABLE" && "$DYNAMODB_TABLE" != "None" ]]; then
  sed -i "s|^DYNAMODB_TABLE=.*|DYNAMODB_TABLE=${DYNAMODB_TABLE}|" "$OUT"
fi

chmod 600 "$OUT"
echo "Wrote ${OUT}"
