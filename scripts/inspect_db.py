"""
ChromaDB Inspector
Quick utility to view stored chunks, page numbers, and statistics
"""

import chromadb
from pathlib import Path
import sys


def inspect_database(db_path: str = "./data/chroma_db"):
    """Inspect ChromaDB contents and print statistics"""
    
    db_path = Path(db_path).resolve()
    
    if not db_path.exists():
        print(f"❌ Database not found at: {db_path}")
        print("   Run the Dagster pipeline first to create it.")
        sys.exit(1)
    
    print("🔍 Inspecting ChromaDB")
    print("=" * 60)
    print(f"📂 Location: {db_path}")
    print()
    
    # Connect to database
    client = chromadb.PersistentClient(path=str(db_path))
    
    # Get collection
    try:
        collection = client.get_collection(name="knowledge_base")
    except Exception as e:
        print(f"❌ Error accessing collection: {e}")
        sys.exit(1)
    
    # Get stats
    count = collection.count()
    print(f"📊 Total Chunks: {count}")
    
    if count == 0:
        print("⚠️  No data in collection. Process some PDFs first!")
        return
    
    # Sample some data
    sample = collection.get(limit=5, include=["documents", "metadatas"])
    
    print("\n📄 Sample Documents (with Page Numbers):")
    print("-" * 60)
    
    for i, (doc, meta) in enumerate(zip(sample["documents"], sample["metadatas"]), 1):
        source = meta.get('source', 'Unknown')
        page = meta.get('page_number', '?')
        total_pages = meta.get('total_pages', '?')
        chunk_idx = meta.get('chunk_index', '?')
        
        print(f"\n[{i}] 📖 Source: {source}")
        print(f"    📑 Page: {page} of {total_pages}")
        print(f"    🔢 Chunk Index: {chunk_idx}")
        print(f"    📝 Text Preview: {doc[:150]}...")
    
    # Get unique sources and page distribution
    all_data = collection.get(include=["metadatas"])
    sources = {}
    
    for meta in all_data["metadatas"]:
        source = meta.get("source", "Unknown")
        page = meta.get("page_number", 0)
        
        if source not in sources:
            sources[source] = {"chunks": 0, "pages": set()}
        
        sources[source]["chunks"] += 1
        sources[source]["pages"].add(page)
    
    print("\n\n📚 Documents in Collection:")
    print("-" * 60)
    for source, info in sorted(sources.items()):
        pages = sorted(info["pages"])
        page_range = f"{min(pages)}-{max(pages)}" if len(pages) > 1 else str(pages[0])
        print(f"  • {source}")
        print(f"    └── {info['chunks']} chunks across pages {page_range}")
    
    # Test a sample query
    print("\n\n🔍 Test Query: 'revenue'")
    print("-" * 60)
    
    results = collection.query(
        query_texts=["revenue growth data center"],
        n_results=3
    )
    
    for i, (doc, meta) in enumerate(zip(results["documents"][0], results["metadatas"][0]), 1):
        source = meta.get('source', 'Unknown')
        page = meta.get('page_number', '?')
        print(f"\n[Result {i}]")
        print(f"  📖 Source: Page {page}, {source}")
        print(f"  📝 Text: {doc[:200]}...")
    
    print("\n\n✅ Inspection complete!")
    print("\n💡 Page number tracking: WORKING" if all(m.get('page_number') for m in all_data["metadatas"]) else "\n⚠️ Some chunks missing page numbers")


if __name__ == "__main__":
    import sys
    db_path = sys.argv[1] if len(sys.argv) > 1 else "./data/chroma_db"
    inspect_database(db_path)
