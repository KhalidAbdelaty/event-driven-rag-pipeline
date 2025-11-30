"""
Component Test Suite
Validates each pipeline component independently
"""

import sys
from pathlib import Path


def test_imports():
    """Test that all required packages are installed"""
    print("🧪 Testing imports...")
    
    try:
        import dagster
        print("   ✅ dagster")
    except ImportError:
        print("   ❌ dagster - Install with: pip install dagster")
        return False
    
    try:
        from langchain_community.document_loaders import PyPDFLoader
        print("   ✅ langchain")
    except ImportError:
        print("   ❌ langchain - Install with: pip install langchain langchain-community")
        return False
    
    try:
        from sentence_transformers import SentenceTransformer
        print("   ✅ sentence-transformers")
    except ImportError:
        print("   ❌ sentence-transformers - Install with: pip install sentence-transformers")
        return False
    
    try:
        import chromadb
        print("   ✅ chromadb")
    except ImportError:
        print("   ❌ chromadb - Install with: pip install chromadb")
        return False
    
    try:
        from groq import Groq
        print("   ✅ groq")
    except ImportError:
        print("   ❌ groq - Install with: pip install groq")
        return False
    
    try:
        import streamlit
        print("   ✅ streamlit")
    except ImportError:
        print("   ❌ streamlit - Install with: pip install streamlit")
        return False
    
    return True


def test_embedding_model():
    """Test embedding model loading and inference"""
    print("\n🧪 Testing embedding model...")
    
    try:
        from sentence_transformers import SentenceTransformer
        
        model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
        print("   ✅ Model loaded")
        
        test_text = ["This is a test sentence"]
        embedding = model.encode(test_text)
        
        print(f"   ✅ Embedding generated: shape={embedding.shape}, dim={embedding.shape[1]}")
        
        return True
    
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_chromadb():
    """Test ChromaDB basic operations"""
    print("\n🧪 Testing ChromaDB...")
    
    try:
        import chromadb
        from chromadb.config import Settings
        
        # Ephemeral client for testing
        client = chromadb.Client()
        
        # Create test collection
        collection = client.create_collection("test_collection")
        print("   ✅ Collection created")
        
        # Add test data
        collection.add(
            documents=["Test document 1", "Test document 2"],
            ids=["id1", "id2"]
        )
        print("   ✅ Documents added")
        
        # Query
        results = collection.query(query_texts=["Test"], n_results=1)
        print(f"   ✅ Query successful: found {len(results['documents'][0])} results")
        
        return True
    
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_groq_connection():
    """Test Groq API connection"""
    print("\n🧪 Testing Groq API...")
    
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    
    if not api_key or api_key == "your_groq_api_key_here":
        print("   ⚠️  GROQ_API_KEY not set in .env file")
        print("   Get your key at: https://console.groq.com/")
        return False
    
    try:
        from groq import Groq
        
        client = Groq(api_key=api_key)
        print("   ✅ Client initialized")
        
        # Test simple completion
        response = client.chat.completions.create(
            model="llama3-8b-8192",
            messages=[{"role": "user", "content": "Say 'test successful' in 2 words"}],
            max_tokens=10
        )
        
        answer = response.choices[0].message.content
        print(f"   ✅ API call successful: {answer}")
        
        return True
    
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False


def test_directory_structure():
    """Test that required directories exist"""
    print("\n🧪 Testing directory structure...")
    
    dirs = [
        "dagster_pipeline",
        "streamlit_app",
        "data/source_pdfs",
        "data/chroma_db"
    ]
    
    all_exist = True
    for dir_path in dirs:
        path = Path(dir_path)
        if path.exists():
            print(f"   ✅ {dir_path}")
        else:
            print(f"   ❌ {dir_path} - missing")
            all_exist = False
    
    return all_exist


def run_all_tests():
    """Run complete test suite"""
    print("=" * 60)
    print("🧪 AI Knowledge Pipeline - Component Tests")
    print("=" * 60)
    
    results = {
        "Imports": test_imports(),
        "Directory Structure": test_directory_structure(),
        "Embedding Model": test_embedding_model(),
        "ChromaDB": test_chromadb(),
        "Groq API": test_groq_connection()
    }
    
    print("\n" + "=" * 60)
    print("📊 Test Summary")
    print("=" * 60)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{test_name:.<40} {status}")
    
    all_passed = all(results.values())
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ All tests passed! System ready.")
    else:
        print("⚠️  Some tests failed. Fix issues before proceeding.")
    print("=" * 60)
    
    return all_passed


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
