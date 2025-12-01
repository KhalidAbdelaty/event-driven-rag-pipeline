"""
AI Knowledge Assistant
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
from dagster_pipeline.config import CHROMA_DB_DIR, COLLECTION_NAME
from dotenv import load_dotenv

# Import authentication module
try:
    from streamlit_app.auth import render_auth_ui, logout, get_current_user
    AUTH_ENABLED = True
except ImportError:
    AUTH_ENABLED = False
    print("Warning: streamlit-authenticator not installed. Running without authentication.")

# Import validation module
from streamlit_app.validation import InputValidator

# Import caching module
from streamlit_app.cache import get_cache

load_dotenv()

# Config
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", 512))
TEMPERATURE = float(os.getenv("TEMPERATURE", 0.2))

# Log directory
LOG_DIR = Path(__file__).parent.parent / "data" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(
    page_title="Knowledge Assistant",
    page_icon=None,
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Authentication check
if AUTH_ENABLED:
    if not render_auth_ui():
        st.stop()  # Stop execution if not authenticated

# Clean minimal CSS
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');
    
    .stApp { background: #09090b; }
    #MainMenu, footer, header { visibility: hidden; }
    .stDeployButton { display: none; }
    
    .block-container { padding-top: 2rem; max-width: 800px; }
    
    h1 {
        font-family: 'Inter', sans-serif;
        font-weight: 600;
        color: #fafafa;
        font-size: 1.75rem;
        margin-bottom: 0.25rem;
    }
    
    .subtitle { color: #71717a; font-size: 0.9rem; margin-bottom: 1rem; }
    .status-bar {
        display: flex;
        gap: 1.5rem;
        padding: 0.75rem 1rem;
        background: #18181b;
        border: 1px solid #27272a;
        border-radius: 6px;
        margin-bottom: 1rem;
        font-size: 0.8rem;
        color: #71717a;
    }
    .status-item { display: flex; align-items: center; gap: 0.4rem; }
    .status-dot { width: 6px; height: 6px; border-radius: 50%; background: #22c55e; }
    .status-dot.warning { background: #f59e0b; }
    
    .template-btn {
        display: inline-block;
        padding: 0.4rem 0.75rem;
        background: #18181b;
        border: 1px solid #27272a;
        border-radius: 4px;
        color: #a1a1aa;
        font-size: 0.8rem;
        margin: 0.25rem;
        cursor: pointer;
        transition: all 0.15s;
    }
    .template-btn:hover { border-color: #3f3f46; color: #e4e4e7; }
    
    .stChatMessage { background: transparent !important; }
    [data-testid="stChatMessageContent"] {
        background: #18181b !important;
        border: 1px solid #27272a !important;
        border-radius: 8px !important;
        padding: 1rem !important;
        color: #e4e4e7 !important;
    }
    
    .stChatInput > div > div {
        background: #18181b !important;
        border: 1px solid #27272a !important;
        border-radius: 8px !important;
    }
    .stChatInput input { color: #fafafa !important; }
    .stChatInput input::placeholder { color: #52525b !important; }
    
    .source-box {
        background: #0f0f12;
        border: 1px solid #27272a;
        border-radius: 6px;
        padding: 0.75rem 1rem;
        margin-top: 0.75rem;
        font-size: 0.8rem;
    }
    .source-label {
        color: #71717a;
        font-size: 0.7rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 0.5rem;
    }
    .source-page {
        display: inline-block;
        background: #27272a;
        color: #a1a1aa;
        padding: 0.2rem 0.5rem;
        border-radius: 4px;
        margin-right: 0.5rem;
        margin-bottom: 0.25rem;
        font-family: monospace;
        font-size: 0.75rem;
    }
    
    .snippet-box {
        background: #0a0a0c;
        border: 1px solid #1f1f23;
        border-radius: 4px;
        padding: 0.6rem 0.8rem;
        margin: 0.4rem 0;
        font-size: 0.75rem;
        color: #a1a1aa;
        font-family: monospace;
        line-height: 1.5;
    }
    .snippet-page {
        color: #6366f1;
        font-weight: 500;
        margin-bottom: 0.3rem;
    }
    
    .latency-text {
        color: #22c55e;
        font-size: 0.75rem;
        margin-top: 0.5rem;
        font-family: monospace;
    }
    
    .stButton > button {
        background: #27272a !important;
        border: 1px solid #3f3f46 !important;
        color: #a1a1aa !important;
        font-size: 0.8rem !important;
    }
    .stSlider label { color: #a1a1aa !important; }
    .stCheckbox label { color: #a1a1aa !important; font-size: 0.85rem !important; }
    
    section[data-testid="stSidebar"] {
        background: #09090b;
        border-right: 1px solid #27272a;
    }
</style>
""", unsafe_allow_html=True)


# Query templates for demos
QUERY_TEMPLATES = [
    "What was NVIDIA total revenue in fiscal 2025?",
    "What are the primary risk factors?",
    "What was the Gaming segment revenue?",
    "What was the gross margin?",
]


def log_query(query: str, pages: list, texts: list, answer: str, latency: float):
    """Log query to JSONL file."""
    entry = {
        "timestamp": datetime.now().isoformat(),
        "query": query,
        "pages": pages,
        "text_previews": [t[:100] for t in texts],
        "answer_preview": answer[:200],
        "latency": latency,
        "model": GROQ_MODEL
    }
    log_file = LOG_DIR / "queries.jsonl"
    with open(log_file, "a") as f:
        f.write(json.dumps(entry) + "\n")


@st.cache_resource
def load_db():
    path = Path(CHROMA_DB_DIR).resolve()
    if not path.exists():
        return None
    try:
        client = chromadb.PersistentClient(path=str(path))
        return client.get_collection(name=COLLECTION_NAME)
    except:
        return None


@st.cache_resource  
def load_llm():
    if not GROQ_API_KEY:
        return None
    return Groq(api_key=GROQ_API_KEY)


def search(query: str, k: int = 5):
    """Search and return docs with full text for verification (with caching)."""
    # Try to get from cache first
    cache = get_cache()
    cached_result = cache.get(query, k)

    if cached_result:
        return (
            cached_result["context"],
            cached_result["sources"],
            cached_result["snippets"]
        )

    # Cache miss - perform search
    col = load_db()
    if not col:
        return "", [], []

    res = col.query(query_texts=[query], n_results=k)
    docs = res["documents"][0]
    metas = res["metadatas"][0]

    sources = []
    snippets = []
    seen_pages = set()

    for doc, meta in zip(docs, metas):
        page = meta.get("page_number", "?")
        sources.append({"page": page, "file": meta.get("source", "")})

        if page not in seen_pages:
            snippets.append({
                "page": page,
                "text": doc[:300] + "..." if len(doc) > 300 else doc
            })
            seen_pages.add(page)

    context = "\n\n".join(docs)

    # Cache the result
    cache.set(query, k, {
        "context": context,
        "sources": sources,
        "snippets": snippets
    })

    return context, sources, snippets


def ask(question: str, context: str, sources: list, detailed: bool = False):
    llm = load_llm()
    if not llm:
        return "Error: LLM not configured", 0
    
    page_list = ", ".join([f"Page {s['page']}" for s in sources[:5]])
    
    if detailed:
        style = "Provide a detailed answer with specific facts and figures."
    else:
        style = "Be concise. Use bullet points for lists (3-5 max)."
    
    prompt = f"""You are a precise assistant. Answer using ONLY the context below.

CONTEXT (from {page_list}):
{context}

QUESTION: {question}

INSTRUCTIONS:
- {style}
- DO NOT mention page numbers - sources are shown separately
- Use exact figures from the context
- If not found, say "This information is not in the provided documents"
"""

    try:
        t0 = time.time()
        resp = llm.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=MAX_TOKENS if not detailed else 768,
            temperature=TEMPERATURE
        )
        latency = time.time() - t0
        answer = resp.choices[0].message.content.replace("$", "\\$")
        return answer, latency
    except Exception as e:
        return f"Error: {e}", 0


# State
if "messages" not in st.session_state:
    st.session_state.messages = []
if "k" not in st.session_state:
    st.session_state.k = 5
if "verification" not in st.session_state:
    st.session_state.verification = False
if "detailed" not in st.session_state:
    st.session_state.detailed = False

# Sidebar
with st.sidebar:
    # User info and logout
    if AUTH_ENABLED:
        current_user = get_current_user()
        if current_user:
            st.markdown(f"👤 **{current_user}**")
            if st.button("🚪 Logout", key="logout_btn"):
                logout()
                st.rerun()
            st.markdown("---")

    st.markdown("**Settings**")
    st.session_state.k = st.slider("Context depth", 3, 10, 5)
    st.session_state.verification = st.checkbox("Verification mode", value=False, 
        help="Show supporting text snippets")
    st.session_state.detailed = st.checkbox("Detailed answers", value=False,
        help="Longer, more detailed responses")
    
    st.markdown("---")
    col = load_db()
    if col:
        st.markdown(f"Database: **{col.count()}** chunks")
    else:
        st.markdown("Database: **Not connected**")
    
    st.markdown(f"Model: **{GROQ_MODEL.split('/')[-1]}**")
    
    st.markdown("---")
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()

# Header
st.title("Knowledge Assistant")
st.markdown('<p class="subtitle">Ask questions about your documents</p>', unsafe_allow_html=True)

# Status bar
col = load_db()
db_count = col.count() if col else 0
db_status = "status-dot" if col else "status-dot warning"
llm_status = "status-dot" if GROQ_API_KEY else "status-dot warning"

st.markdown(f'''
<div class="status-bar">
    <div class="status-item"><span class="{db_status}"></span> {db_count} chunks</div>
    <div class="status-item"><span class="{llm_status}"></span> {GROQ_MODEL.split("/")[-1]}</div>
    <div class="status-item">k={st.session_state.k}</div>
</div>
''', unsafe_allow_html=True)

# Query templates
st.markdown('<p style="color:#52525b;font-size:0.75rem;margin-bottom:0.5rem;">Try a question:</p>', unsafe_allow_html=True)
template_cols = st.columns(2)
for i, tmpl in enumerate(QUERY_TEMPLATES):
    with template_cols[i % 2]:
        if st.button(tmpl[:40] + "..." if len(tmpl) > 40 else tmpl, key=f"tmpl_{i}"):
            st.session_state.pending_query = tmpl

st.markdown("---")

# Chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        
        if msg["role"] == "assistant":
            # Sources
            if msg.get("sources"):
                pages = list(set([str(s["page"]) for s in msg["sources"]]))
                pages_html = "".join([
                    f'<span class="source-page">Page {p}</span>' 
                    for p in sorted(pages, key=lambda x: int(x) if x.isdigit() else 0)
                ])
                st.markdown(f'''
                <div class="source-box">
                    <div class="source-label">Sources</div>
                    {pages_html}
                </div>
                ''', unsafe_allow_html=True)
            
            # Verification snippets
            if msg.get("snippets") and st.session_state.verification:
                st.markdown('<div class="source-label" style="margin-top:1rem;">Supporting Text</div>', unsafe_allow_html=True)
                for snip in msg["snippets"][:3]:
                    st.markdown(f'''
                    <div class="snippet-box">
                        <div class="snippet-page">Page {snip["page"]}</div>
                        {snip["text"][:250]}...
                    </div>
                    ''', unsafe_allow_html=True)
            
            # Latency
            if msg.get("latency"):
                st.markdown(f'<p class="latency-text">{msg["latency"]:.2f}s</p>', unsafe_allow_html=True)

# Handle template click
if "pending_query" in st.session_state:
    prompt = st.session_state.pending_query
    del st.session_state.pending_query
else:
    prompt = st.chat_input("Ask a question...")

# Process input
if prompt:
    # Validate and sanitize input
    try:
        prompt = InputValidator.sanitize_query(prompt)
        k = InputValidator.validate_k(st.session_state.k)
    except ValueError as e:
        st.error(f"Invalid input: {e}")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner(""):
            context, sources, snippets = search(prompt, k)
            
            if not context:
                answer = "No documents found. Please run the Dagster pipeline first."
                latency = 0
                sources = []
                snippets = []
            else:
                answer, latency = ask(prompt, context, sources, st.session_state.detailed)
                
                # Log query
                pages = [s["page"] for s in sources]
                texts = [s["text"] for s in snippets]
                log_query(prompt, pages, texts, answer, latency)
        
        st.markdown(answer)
        
        if sources:
            pages = list(set([str(s["page"]) for s in sources]))
            pages_html = "".join([
                f'<span class="source-page">Page {p}</span>' 
                for p in sorted(pages, key=lambda x: int(x) if x.isdigit() else 0)
            ])
            st.markdown(f'''
            <div class="source-box">
                <div class="source-label">Sources</div>
                {pages_html}
            </div>
            ''', unsafe_allow_html=True)
        
        # Show verification snippets
        if snippets and st.session_state.verification:
            st.markdown('<div class="source-label" style="margin-top:1rem;">Supporting Text</div>', unsafe_allow_html=True)
            for snip in snippets[:3]:
                st.markdown(f'''
                <div class="snippet-box">
                    <div class="snippet-page">Page {snip["page"]}</div>
                    {snip["text"][:250]}...
                </div>
                ''', unsafe_allow_html=True)
        
        if latency > 0:
            st.markdown(f'<p class="latency-text">{latency:.2f}s</p>', unsafe_allow_html=True)
    
    st.session_state.messages.append({
        "role": "assistant", 
        "content": answer,
        "sources": sources,
        "snippets": snippets,
        "latency": latency
    })
    st.rerun()
