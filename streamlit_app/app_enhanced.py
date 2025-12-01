"""
AI Knowledge Assistant - Enhanced Version
With document management, conversational memory, confidence scores, filtering, and export
"""

import streamlit as st
import chromadb
from groq import Groq
from pathlib import Path
import os
import sys
import time
import json
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent))
from dagster_pipeline.config import CHROMA_DB_DIR, COLLECTION_NAME, SOURCE_DOCS_DIR
from dotenv import load_dotenv

# Import authentication module
try:
    from streamlit_app.auth import render_auth_ui, logout, get_current_user
    AUTH_ENABLED = True
except ImportError:
    AUTH_ENABLED = False

# Import new modules
from streamlit_app.validation import InputValidator
from streamlit_app.cache import get_cache
from streamlit_app.document_manager import DocumentManager, render_document_manager_ui
from streamlit_app.conversation import ConversationMemory, build_conversational_prompt
from streamlit_app.features import (
    DocumentFilter, ConfidenceScorer,
    render_confidence_score, render_export_buttons
)
from utils.logging_config import get_ui_logger

load_dotenv()

# Initialize logger
logger = get_ui_logger()

# Config
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", 512))
TEMPERATURE = float(os.getenv("TEMPERATURE", 0.2))

st.set_page_config(
    page_title="Knowledge Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Authentication check
if AUTH_ENABLED:
    if not render_auth_ui():
        st.stop()

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "k" not in st.session_state:
    st.session_state.k = 5
if "verification" not in st.session_state:
    st.session_state.verification = False
if "detailed" not in st.session_state:
    st.session_state.detailed = False
if "conversation_memory" not in st.session_state:
    st.session_state.conversation_memory = ConversationMemory(max_turns=5)
if "show_confidence" not in st.session_state:
    st.session_state.show_confidence = True
if "selected_documents" not in st.session_state:
    st.session_state.selected_documents = None

# Custom CSS
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');

    .stApp { background: #09090b; font-family: 'Inter', sans-serif; }
    #MainMenu, footer, header { visibility: hidden; }
    .stDeployButton { display: none; }

    .block-container { padding-top: 2rem; }

    h1 {
        font-weight: 600;
        color: #fafafa;
        font-size: 1.75rem;
        margin-bottom: 0.5rem;
    }

    h2, h3 {
        color: #e4e4e7;
        font-weight: 600;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 2rem;
        background-color: #18181b;
        border-radius: 8px;
        padding: 0.5rem;
    }

    .stTabs [data-baseweb="tab"] {
        color: #71717a;
        font-weight: 500;
    }

    .stTabs [aria-selected="true"] {
        color: #fafafa;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def load_db():
    """Load ChromaDB collection."""
    path = Path(CHROMA_DB_DIR).resolve()
    if not path.exists():
        return None
    try:
        client = chromadb.PersistentClient(path=str(path))
        return client.get_collection(name=COLLECTION_NAME)
    except Exception as e:
        logger.error("Failed to load database", error=str(e))
        return None


@st.cache_resource
def load_llm():
    """Load Groq LLM client."""
    if not GROQ_API_KEY:
        return None
    return Groq(api_key=GROQ_API_KEY)


def search_with_filter(query: str, k: int = 5, document_filters: list = None):
    """Search with caching and document filtering."""
    cache = get_cache()
    cache_key = f"{query}:{k}:{document_filters}"

    # Try cache (Note: document filters affect cache key)
    if not document_filters:  # Only cache unfiltered queries
        cached_result = cache.get(query, k)
        if cached_result:
            logger.info("Cache hit", query=query, k=k)
            return (
                cached_result["context"],
                cached_result["sources"],
                cached_result["snippets"],
                cached_result.get("distances", [])
            )

    col = load_db()
    if not col:
        logger.warning("Database not available")
        return "", [], [], []

    # Use filtered search
    docs, metas, distances = DocumentFilter.filter_by_documents(
        col, query, k, document_filters
    )

    sources = []
    snippets = []
    seen_pages = set()

    for doc, meta in zip(docs, metas):
        page = meta.get("page_number", "?")
        sources.append({
            "page": page,
            "file": meta.get("source", ""),
            "section": meta.get("section")
        })

        if page not in seen_pages:
            snippets.append({
                "page": page,
                "text": doc[:300] + "..." if len(doc) > 300 else doc
            })
            seen_pages.add(page)

    context = "\n\n".join(docs)

    # Cache if not filtered
    if not document_filters and context:
        cache.set(query, k, {
            "context": context,
            "sources": sources,
            "snippets": snippets,
            "distances": distances
        })
        logger.info("Query cached", query=query, k=k)

    return context, sources, snippets, distances


# Sidebar
with st.sidebar:
    # User info
    if AUTH_ENABLED:
        current_user = get_current_user()
        if current_user:
            st.markdown(f"👤 **{current_user}**")
            if st.button("🚪 Logout", key="logout_btn"):
                logout()
                st.rerun()
            st.markdown("---")

    st.markdown("### ⚙️ Settings")

    # Query settings
    st.session_state.k = st.slider("Results to retrieve", 3, 10, 5)
    st.session_state.detailed = st.checkbox("Detailed answers", value=False)
    st.session_state.verification = st.checkbox("Show source text", value=False)
    st.session_state.show_confidence = st.checkbox("Show confidence scores", value=True)

    # Document filter
    st.markdown("### 📁 Document Filter")
    col = load_db()
    available_docs = DocumentFilter.get_available_documents(col)

    if available_docs:
        filter_all = st.checkbox("All documents", value=True, key="filter_all")

        if not filter_all:
            selected = st.multiselect(
                "Select documents",
                available_docs,
                default=available_docs[:1] if available_docs else []
            )
            st.session_state.selected_documents = selected if selected else None
        else:
            st.session_state.selected_documents = None
    else:
        st.info("No documents available")

    st.markdown("---")

    # Stats
    if col:
        st.metric("Total Chunks", col.count())
    else:
        st.warning("Database not connected")

    st.markdown(f"**Model:** {GROQ_MODEL.split('/')[-1]}")

    # Conversation controls
    st.markdown("---")
    st.markdown("### 💬 Conversation")

    summary = st.session_state.conversation_memory.get_conversation_summary()
    st.metric("Turns", summary["total_turns"])

    if summary["current_topic"]:
        st.info(f"Topic: **{summary['current_topic']}**")

    if st.button("Clear conversation", key="clear_conv"):
        st.session_state.conversation_memory.clear()
        st.session_state.messages = []
        st.rerun()


# Main content - Tabs
tab1, tab2, tab3 = st.tabs(["💬 Chat", "📁 Documents", "📊 Analytics"])

with tab1:
    # Chat interface
    st.title("🤖 Knowledge Assistant")

    # Query templates
    QUERY_TEMPLATES = [
        "What was the total revenue?",
        "What are the primary risk factors?",
        "What was the year-over-year growth?",
        "Summarize the financial performance",
    ]

    st.markdown("**Try a question:**")
    template_cols = st.columns(2)
    for i, tmpl in enumerate(QUERY_TEMPLATES):
        with template_cols[i % 2]:
            if st.button(tmpl, key=f"tmpl_{i}"):
                st.session_state.pending_query = tmpl

    st.markdown("---")

    # Chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

            if msg["role"] == "assistant":
                # Sources
                if msg.get("sources"):
                    pages = sorted(set(str(s["page"]) for s in msg["sources"]))
                    st.info(f"📄 Sources: Pages {', '.join(pages)}")

                # Confidence score
                if msg.get("confidence") and st.session_state.show_confidence:
                    render_confidence_score(msg["confidence"])

                # Verification snippets
                if msg.get("snippets") and st.session_state.verification:
                    with st.expander("📝 Source Text"):
                        for snip in msg["snippets"][:3]:
                            st.markdown(f"**Page {snip['page']}:**")
                            st.text(snip["text"][:250])

                # Latency
                if msg.get("latency"):
                    st.caption(f"⏱️ {msg['latency']:.2f}s")

    # Handle input
    if "pending_query" in st.session_state:
        prompt = st.session_state.pending_query
        del st.session_state.pending_query
    else:
        prompt = st.chat_input("Ask a question...")

    # Process query
    if prompt:
        try:
            # Validate
            prompt = InputValidator.sanitize_query(prompt)
            k = InputValidator.validate_k(st.session_state.k)
        except ValueError as e:
            st.error(f"Invalid input: {e}")
            st.stop()

        # Reformulate with conversation context
        reformulated_query = st.session_state.conversation_memory.reformulate_query(prompt)
        logger.info("Query received", original=prompt, reformulated=reformulated_query, user=get_current_user() if AUTH_ENABLED else "anonymous")

        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                # Search with filtering
                context, sources, snippets, distances = search_with_filter(
                    reformulated_query,
                    k,
                    st.session_state.selected_documents
                )

                if not context:
                    answer = "No documents found. Please run the Dagster pipeline first."
                    latency = 0
                    confidence = None
                else:
                    # Build conversational prompt
                    llm_prompt = build_conversational_prompt(
                        query=prompt,
                        context=context,
                        sources=sources,
                        conversation_memory=st.session_state.conversation_memory,
                        detailed=st.session_state.detailed
                    )

                    # Generate answer
                    llm = load_llm()
                    if not llm:
                        st.error("LLM not configured")
                        st.stop()

                    try:
                        t0 = time.time()
                        resp = llm.chat.completions.create(
                            model=GROQ_MODEL,
                            messages=[{"role": "user", "content": llm_prompt}],
                            max_tokens=MAX_TOKENS if not st.session_state.detailed else 768,
                            temperature=TEMPERATURE
                        )
                        latency = time.time() - t0
                        answer = resp.choices[0].message.content

                        logger.info("Answer generated", latency=latency, sources_count=len(sources))

                    except Exception as e:
                        answer = f"Error: {e}"
                        latency = 0
                        logger.error("Answer generation failed", error=str(e))

                    # Calculate confidence
                    confidence = ConfidenceScorer.calculate_confidence(
                        distances=distances,
                        num_results=len(sources),
                        answer_length=len(answer)
                    )

                    # Add to conversation memory
                    st.session_state.conversation_memory.add_turn(
                        query=prompt,
                        answer=answer,
                        sources=sources,
                        latency=latency
                    )

            st.markdown(answer)

            if sources:
                pages = sorted(set(str(s["page"]) for s in sources))
                st.info(f"📄 Sources: Pages {', '.join(pages)}")

            if confidence and st.session_state.show_confidence:
                render_confidence_score(confidence)

            if snippets and st.session_state.verification:
                with st.expander("📝 Source Text"):
                    for snip in snippets[:3]:
                        st.markdown(f"**Page {snip['page']}:**")
                        st.text(snip["text"][:250])

            if latency > 0:
                st.caption(f"⏱️ {latency:.2f}s")

        # Save message
        st.session_state.messages.append({
            "role": "assistant",
            "content": answer,
            "sources": sources,
            "snippets": snippets,
            "latency": latency,
            "confidence": confidence
        })
        st.rerun()

    # Export functionality
    if st.session_state.messages:
        render_export_buttons(st.session_state.messages)

with tab2:
    # Document management
    doc_manager = DocumentManager(SOURCE_DOCS_DIR, CHROMA_DB_DIR, COLLECTION_NAME)
    render_document_manager_ui(doc_manager)

with tab3:
    # Analytics
    st.markdown("### 📊 Analytics & Insights")

    col = load_db()
    if not col:
        st.warning("Database not connected")
    else:
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Chunks", col.count())

        with col2:
            conv_summary = st.session_state.conversation_memory.get_conversation_summary()
            st.metric("Conversation Turns", conv_summary["total_turns"])

        with col3:
            if conv_summary["avg_latency"]:
                st.metric("Avg Latency", f"{conv_summary['avg_latency']:.2f}s")

        # Conversation export
        if st.session_state.conversation_memory.turns:
            st.markdown("---")
            st.markdown("#### Export Conversation")

            conv_json = st.session_state.conversation_memory.export_conversation()
            st.download_button(
                label="📥 Download Conversation (JSON)",
                data=conv_json,
                file_name=f"conversation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json"
            )
