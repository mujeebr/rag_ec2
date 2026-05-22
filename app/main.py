"""Streamlit chat UI entrypoint.

Browser-facing app: session management, streamed answers, sidebar settings.
Run: `streamlit run app/main.py` or via Docker `app` service on EC2.
"""

import sys
import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from loguru import logger

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rag.agent.factory import build_rag_agent
from rag.agent.graph import RAGAgent
from rag.config import get_settings

load_dotenv(ROOT / ".env")
get_settings.cache_clear()


def _configure_logging(level: str) -> None:
    """Send loguru output to stderr at the configured log level."""
    logger.remove()
    logger.add(sys.stderr, level=level)


def _init_session() -> None:
    """Create Streamlit session id and message list on first load."""
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "messages" not in st.session_state:
        st.session_state.messages = []


@st.cache_resource
def _get_agent() -> RAGAgent:
    """Build and cache the RAG agent for the lifetime of the Streamlit process."""
    settings = get_settings()
    return build_rag_agent(settings)


def main() -> None:
    """Render the Streamlit chat UI and handle user messages."""
    settings = get_settings()
    _configure_logging(settings.log_level)
    _init_session()

    st.set_page_config(page_title="RAG Workshop", page_icon="💬", layout="wide")
    st.title("RAG Workshop Chat")
    st.caption(
        "Ask questions about your ingested documents. "
        f"Session: `{st.session_state.session_id[:8]}...`"
    )

    if not settings.openai_api_key:
        st.error("Set `OPENAI_API_KEY` in your `.env` file.")
        st.stop()

    with st.sidebar:
        st.subheader("Settings")
        st.write(f"Model: `{settings.openai_chat_model}`")
        st.write(f"Collection: `{settings.chroma_collection}`")
        if st.button("New conversation"):
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.messages = []
            st.rerun()

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask a question about your documents..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            try:
                agent = _get_agent()
                placeholder = st.empty()
                full_response = ""
                for token in agent.stream(
                    st.session_state.session_id,
                    prompt,
                ):
                    full_response += token
                    placeholder.markdown(full_response + "▌")
                placeholder.markdown(full_response)
            except Exception as exc:
                logger.exception("Query failed")
                full_response = f"Error: {exc}"
                st.error(full_response)

        st.session_state.messages.append(
            {"role": "assistant", "content": full_response}
        )


if __name__ == "__main__":
    main()
