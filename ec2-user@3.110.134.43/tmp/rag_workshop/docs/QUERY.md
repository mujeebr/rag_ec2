# Query Pipeline — Testing Guide

After ingestion (`data/chroma/` populated), run the chat UI.

## 1. Install new dependencies

```bash
cd /Users/mac/Downloads/rag_workshop
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Configure `.env`

Required:

```env
OPENAI_API_KEY=sk-...
OPENAI_CHAT_MODEL=gpt-4o
CHROMA_PERSIST_DIR=./data/chroma
```

Optional (defaults work locally):

```env
RETRIEVER_TOP_K=20
RERANK_TOP_K=5
USE_LLM_RERANK=false
REDIS_URL=          # empty = sessions in ./data/sessions/
```

## 3. Start Streamlit

```bash
streamlit run app/main.py
```

Open http://localhost:8501 and ask questions about your ingested docs, e.g.:

- For `sample.md`: "What is retrieval-augmented generation?"
- For your CV: "What is the candidate's experience?"

## 4. What runs per question

1. Load chat history (local JSON or Redis)
2. **Hybrid retrieve**: Chroma semantic + BM25 → RRF fusion
3. **Rerank** to top `RERANK_TOP_K` chunks
4. **GPT-4o** answer grounded in context
5. Persist user + assistant messages

## 5. Unit tests

```bash
pytest tests/ -v
```

## 6. Redis (production / Docker)

When using Docker Compose with a Redis service:

```env
REDIS_URL=redis://redis:6379/0
```

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Empty / generic answers | Run ingestion first; check `data/chroma/` |
| `Collection is empty` in logs | `python scripts/ingest.py --path ./docs` |
| OpenAI errors | Verify API key and billing |
| Slow first question | BM25 builds index from Chroma on first retrieve |
