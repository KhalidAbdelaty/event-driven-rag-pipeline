"""
Query Logger
Logs all retrieval queries and results for analysis.
"""

import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional

LOG_DIR = Path(__file__).parent.parent / "data" / "logs"


def ensure_log_dir():
    """Create log directory if it doesn't exist."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def log_query(
    query: str,
    retrieved_pages: List[int],
    retrieved_texts: List[str],
    answer: str,
    latency: float,
    model: str = "",
    k: int = 5
):
    """
    Log a query and its results to a JSONL file.
    """
    ensure_log_dir()
    
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "query": query,
        "retrieved_pages": retrieved_pages,
        "retrieved_text_previews": [t[:100] for t in retrieved_texts],
        "answer_preview": answer[:200] if answer else "",
        "latency": latency,
        "model": model,
        "k": k
    }
    
    log_file = LOG_DIR / "queries.jsonl"
    
    with open(log_file, "a") as f:
        f.write(json.dumps(log_entry) + "\n")
    
    return log_entry


def get_recent_queries(n: int = 10) -> List[Dict]:
    """
    Get the n most recent queries from the log.
    """
    log_file = LOG_DIR / "queries.jsonl"
    
    if not log_file.exists():
        return []
    
    queries = []
    with open(log_file, "r") as f:
        for line in f:
            if line.strip():
                queries.append(json.loads(line))
    
    return queries[-n:]


def get_query_stats() -> Dict:
    """
    Get statistics about logged queries.
    """
    log_file = LOG_DIR / "queries.jsonl"
    
    if not log_file.exists():
        return {"total_queries": 0}
    
    queries = []
    with open(log_file, "r") as f:
        for line in f:
            if line.strip():
                queries.append(json.loads(line))
    
    if not queries:
        return {"total_queries": 0}
    
    latencies = [q.get("latency", 0) for q in queries]
    
    return {
        "total_queries": len(queries),
        "avg_latency": sum(latencies) / len(latencies),
        "min_latency": min(latencies),
        "max_latency": max(latencies),
        "queries_under_2s": sum(1 for l in latencies if l < 2),
        "queries_under_2s_pct": sum(1 for l in latencies if l < 2) / len(latencies) * 100
    }


def clear_logs():
    """Clear all query logs."""
    log_file = LOG_DIR / "queries.jsonl"
    if log_file.exists():
        log_file.unlink()

