"""LangGraph RAG agent: retrieve → rerank → answer → persist history."""

from collections.abc import Iterator
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from loguru import logger

from rag.agent.prompts import ANSWER_PROMPT, SYSTEM_PROMPT, format_context, format_history
from rag.agent.state import AgentState
from rag.domain.query_models import ChatMessage
from rag.retrieval.protocols import IReranker, IRetriever
from rag.storage.chat_protocols import IChatHistoryStore


class RAGAgent:
    def __init__(
        self,
        retriever: IRetriever,
        reranker: IReranker,
        chat_store: IChatHistoryStore,
        llm: ChatOpenAI,
        *,
        retriever_top_k: int = 20,
        rerank_top_k: int = 5,
        max_history_turns: int = 10,
    ) -> None:
        self._retriever = retriever
        self._reranker = reranker
        self._chat_store = chat_store
        self._llm = llm
        self._retriever_top_k = retriever_top_k
        self._rerank_top_k = rerank_top_k
        self._max_history = max_history_turns * 2
        self._graph = self._build_graph()

    def _build_graph(self) -> Any:
        workflow = StateGraph(AgentState)

        workflow.add_node("load_history", self._load_history)
        workflow.add_node("retrieve", self._retrieve)
        workflow.add_node("rerank", self._rerank)
        workflow.add_node("answer", self._answer)
        workflow.add_node("persist_history", self._persist_history)

        workflow.set_entry_point("load_history")
        workflow.add_edge("load_history", "retrieve")
        workflow.add_edge("retrieve", "rerank")
        workflow.add_edge("rerank", "answer")
        workflow.add_edge("answer", "persist_history")
        workflow.add_edge("persist_history", END)

        return workflow.compile()

    def _load_history(self, state: AgentState) -> dict:
        history = self._chat_store.get_messages(
            state["session_id"],
            limit=self._max_history,
        )
        return {"history": history}

    def _retrieve(self, state: AgentState) -> dict:
        chunks = self._retriever.retrieve(
            state["question"],
            self._retriever_top_k,
        )
        logger.info("Retrieved {} chunks for query", len(chunks))
        return {"retrieved_chunks": chunks}

    def _rerank(self, state: AgentState) -> dict:
        reranked = self._reranker.rerank(
            state["question"],
            state["retrieved_chunks"],
            self._rerank_top_k,
        )
        return {"reranked_chunks": reranked}

    def _answer(self, state: AgentState) -> dict:
        prompt = ANSWER_PROMPT.format(
            context=format_context(state["reranked_chunks"]),
            history=format_history(state["history"]),
            question=state["question"],
        )
        response = self._llm.invoke(
            [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
        )
        answer = str(response.content)
        return {"answer": answer}

    def _persist_history(self, state: AgentState) -> dict:
        session_id = state["session_id"]
        self._chat_store.append(
            session_id,
            ChatMessage(role="user", content=state["question"]),
        )
        self._chat_store.append(
            session_id,
            ChatMessage(role="assistant", content=state["answer"]),
        )
        return {}

    def invoke(self, session_id: str, question: str) -> str:
        result = self._graph.invoke(
            {
                "session_id": session_id,
                "question": question,
                "history": [],
                "retrieved_chunks": [],
                "reranked_chunks": [],
                "answer": "",
            }
        )
        return result["answer"]

    def stream(self, session_id: str, question: str) -> Iterator[str]:
        """Run graph then stream the final answer in chunks for the UI."""
        state = self._graph.invoke(
            {
                "session_id": session_id,
                "question": question,
                "history": [],
                "retrieved_chunks": [],
                "reranked_chunks": [],
                "answer": "",
            }
        )
        answer = state["answer"]
        # Stream in small chunks for a typing effect in Streamlit
        chunk_size = 12
        for i in range(0, len(answer), chunk_size):
            yield answer[i : i + chunk_size]
