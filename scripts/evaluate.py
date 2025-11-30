"""
RAG Evaluation Harness
Runs a fixed set of test questions and evaluates retrieval accuracy.
"""

import sys
from pathlib import Path
import json
from datetime import datetime

sys.path.append(str(Path(__file__).parent.parent))

import chromadb
from groq import Groq
from dotenv import load_dotenv
import os

load_dotenv()

from dagster_pipeline.config import CHROMA_DB_DIR, COLLECTION_NAME

# Test cases: question, expected_keywords, expected_pages (approximate)
TEST_CASES = [
    {
        "id": "total_revenue",
        "question": "What was NVIDIA total revenue in fiscal 2025?",
        "expected_keywords": ["130.5", "billion"],
        "expected_pages": [18, 40, 130],
        "description": "Total revenue figure"
    },
    {
        "id": "revenue_growth",
        "question": "What was NVIDIA's year-over-year revenue growth in fiscal 2025?",
        "expected_keywords": ["114%", "114"],
        "expected_pages": [18, 40],
        "description": "YoY growth percentage"
    },
    {
        "id": "data_center",
        "question": "What was the Data Center segment revenue?",
        "expected_keywords": ["data center", "compute"],
        "expected_pages": [18, 19, 133],
        "description": "Data center revenue"
    },
    {
        "id": "gaming_revenue",
        "question": "What was the Gaming segment revenue?",
        "expected_keywords": ["gaming", "graphics", "14"],
        "expected_pages": [18, 133],
        "description": "Gaming segment"
    },
    {
        "id": "risk_factors",
        "question": "What are the primary risk factors for NVIDIA?",
        "expected_keywords": ["risk", "competition", "technology"],
        "expected_pages": [14, 95, 103],
        "description": "Risk factors section"
    },
    {
        "id": "gross_margin",
        "question": "What was NVIDIA's gross margin in fiscal 2025?",
        "expected_keywords": ["75", "margin", "gross"],
        "expected_pages": [18, 130],
        "description": "Gross margin percentage"
    }
]


def load_database():
    """Load ChromaDB collection."""
    path = Path(CHROMA_DB_DIR).resolve()
    if not path.exists():
        return None
    client = chromadb.PersistentClient(path=str(path))
    return client.get_collection(name=COLLECTION_NAME)


def load_llm():
    """Load Groq client."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


def evaluate_retrieval(collection, question: str, expected_pages: list, k: int = 5):
    """
    Evaluate if retrieval returns relevant pages.
    Returns: (retrieved_pages, page_overlap_score, retrieved_texts)
    """
    results = collection.query(query_texts=[question], n_results=k)
    
    retrieved_pages = []
    retrieved_texts = []
    
    for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
        page = meta.get("page_number", 0)
        retrieved_pages.append(page)
        retrieved_texts.append({
            "page": page,
            "preview": doc[:200] + "..." if len(doc) > 200 else doc
        })
    
    # Calculate overlap with expected pages
    overlap = len(set(retrieved_pages) & set(expected_pages))
    score = overlap / len(expected_pages) if expected_pages else 0
    
    return retrieved_pages, score, retrieved_texts


def evaluate_answer(llm, question: str, context: str, expected_keywords: list):
    """
    Generate answer and check for expected keywords.
    Returns: (answer, keyword_matches, latency)
    """
    import time
    
    prompt = f"""Answer based on the context only. Be concise.

Context: {context}

Question: {question}

Answer:"""

    t0 = time.time()
    response = llm.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        messages=[{"role": "user", "content": prompt}],
        max_tokens=256,
        temperature=0.1
    )
    latency = time.time() - t0
    
    answer = response.choices[0].message.content.lower()
    
    # Check keyword matches
    matches = []
    for kw in expected_keywords:
        if kw.lower() in answer:
            matches.append(kw)
    
    keyword_score = len(matches) / len(expected_keywords) if expected_keywords else 0
    
    return response.choices[0].message.content, matches, keyword_score, latency


def run_evaluation(verbose: bool = True):
    """Run full evaluation suite."""
    collection = load_database()
    llm = load_llm()
    
    if not collection:
        print("ERROR: Database not found. Run the pipeline first.")
        return None
    
    if not llm:
        print("ERROR: GROQ_API_KEY not set.")
        return None
    
    results = {
        "timestamp": datetime.now().isoformat(),
        "total_tests": len(TEST_CASES),
        "tests": [],
        "summary": {}
    }
    
    total_retrieval_score = 0
    total_keyword_score = 0
    total_latency = 0
    
    print("=" * 60)
    print("RAG EVALUATION HARNESS")
    print("=" * 60)
    print()
    
    for i, test in enumerate(TEST_CASES, 1):
        print(f"[{i}/{len(TEST_CASES)}] {test['description']}")
        print(f"    Question: {test['question']}")
        
        # Evaluate retrieval
        pages, retrieval_score, texts = evaluate_retrieval(
            collection, test["question"], test["expected_pages"]
        )
        
        # Build context from retrieved texts
        context = "\n\n".join([t["preview"] for t in texts])
        
        # Evaluate answer
        answer, matches, keyword_score, latency = evaluate_answer(
            llm, test["question"], context, test["expected_keywords"]
        )
        
        total_retrieval_score += retrieval_score
        total_keyword_score += keyword_score
        total_latency += latency
        
        test_result = {
            "id": test["id"],
            "question": test["question"],
            "retrieved_pages": pages,
            "expected_pages": test["expected_pages"],
            "retrieval_score": retrieval_score,
            "answer_preview": answer[:150] + "..." if len(answer) > 150 else answer,
            "keyword_matches": matches,
            "keyword_score": keyword_score,
            "latency": latency
        }
        results["tests"].append(test_result)
        
        if verbose:
            print(f"    Retrieved pages: {pages}")
            print(f"    Retrieval score: {retrieval_score:.0%}")
            print(f"    Keywords found: {matches}")
            print(f"    Latency: {latency:.2f}s")
            print()
    
    # Summary
    n = len(TEST_CASES)
    results["summary"] = {
        "avg_retrieval_score": total_retrieval_score / n,
        "avg_keyword_score": total_keyword_score / n,
        "avg_latency": total_latency / n,
        "passed": sum(1 for t in results["tests"] if t["retrieval_score"] > 0.3 and t["keyword_score"] > 0.3)
    }
    
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Tests passed: {results['summary']['passed']}/{n}")
    print(f"Avg retrieval accuracy: {results['summary']['avg_retrieval_score']:.0%}")
    print(f"Avg keyword accuracy: {results['summary']['avg_keyword_score']:.0%}")
    print(f"Avg latency: {results['summary']['avg_latency']:.2f}s")
    print()
    
    # Save results
    log_dir = Path(__file__).parent.parent / "data" / "logs"
    log_dir.mkdir(exist_ok=True)
    
    log_file = log_dir / f"eval_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_file, "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"Results saved to: {log_file}")
    
    return results


if __name__ == "__main__":
    run_evaluation()

