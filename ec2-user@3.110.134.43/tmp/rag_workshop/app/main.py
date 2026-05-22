"""Streamlit chat UI for the RAG workshop."""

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
from rag.config import get_settings

load_dotenv(ROOT / ".env")
get_settings.cache_clear()


def _configure_logging(level: str) -> None:
    logger.remove()
    logger.add(sys.stderr, level=level)


def _init_session() -> None:
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "messages" not in st.session_state:
        st.session_state.messages = []


@st.cache_resource
def _get_agent():
    settings = get_settings()
    return build_rag_agent(settings)


def main() -> None:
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
