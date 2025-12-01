"""
Document Management Module
Handles document upload, viewing, deletion, and filtering
"""

import streamlit as st
from pathlib import Path
from typing import List, Dict, Optional
import chromadb
from datetime import datetime
import os


class DocumentManager:
    """Manages document operations in the UI."""

    def __init__(self, source_dir: Path, db_dir: Path, collection_name: str):
        """
        Initialize document manager.

        Args:
            source_dir: Directory containing source PDFs
            db_dir: ChromaDB directory
            collection_name: Name of ChromaDB collection
        """
        self.source_dir = Path(source_dir)
        self.db_dir = Path(db_dir)
        self.collection_name = collection_name

        # Ensure directories exist
        self.source_dir.mkdir(parents=True, exist_ok=True)

    def get_collection(self) -> Optional[chromadb.Collection]:
        """Get ChromaDB collection."""
        try:
            client = chromadb.PersistentClient(path=str(self.db_dir))
            return client.get_collection(name=self.collection_name)
        except:
            return None

    def list_documents(self) -> List[Dict]:
        """
        List all documents with metadata.

        Returns:
            List of document dictionaries with stats
        """
        documents = []
        collection = self.get_collection()

        # Get documents from ChromaDB
        indexed_docs = {}
        if collection:
            try:
                results = collection.get(include=["metadatas"])
                metadatas = results["metadatas"]

                for meta in metadatas:
                    source = meta.get("source", "unknown")
                    if source not in indexed_docs:
                        indexed_docs[source] = {
                            "chunks": 0,
                            "pages": set(),
                            "sections": set()
                        }

                    indexed_docs[source]["chunks"] += 1
                    page = meta.get("page_number")
                    if page:
                        indexed_docs[source]["pages"].add(page)
                    section = meta.get("section")
                    if section:
                        indexed_docs[source]["sections"].add(section)

            except Exception as e:
                st.error(f"Error reading database: {e}")

        # Get physical files
        pdf_files = list(self.source_dir.glob("*.pdf"))

        for pdf_path in pdf_files:
            stat = pdf_path.stat()
            filename = pdf_path.name

            doc_info = {
                "filename": filename,
                "path": str(pdf_path),
                "size": stat.st_size,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "modified": datetime.fromtimestamp(stat.st_mtime),
                "indexed": filename in indexed_docs,
                "chunks": indexed_docs.get(filename, {}).get("chunks", 0),
                "pages": len(indexed_docs.get(filename, {}).get("pages", set())),
                "sections": len(indexed_docs.get(filename, {}).get("sections", set()))
            }
            documents.append(doc_info)

        # Sort by modified date (newest first)
        documents.sort(key=lambda x: x["modified"], reverse=True)

        return documents

    def delete_document(self, filename: str) -> tuple[bool, str]:
        """
        Delete a document and its embeddings.

        Args:
            filename: Name of file to delete

        Returns:
            Tuple of (success, message)
        """
        try:
            # Delete from ChromaDB
            collection = self.get_collection()
            if collection:
                collection.delete(where={"source": filename})

            # Delete physical file
            file_path = self.source_dir / filename
            if file_path.exists():
                file_path.unlink()

            return True, f"Successfully deleted {filename}"

        except Exception as e:
            return False, f"Error deleting {filename}: {str(e)}"

    def upload_document(self, uploaded_file) -> tuple[bool, str]:
        """
        Save uploaded file to source directory.

        Args:
            uploaded_file: Streamlit UploadedFile object

        Returns:
            Tuple of (success, message)
        """
        try:
            # Validate file type
            if not uploaded_file.name.endswith('.pdf'):
                return False, "Only PDF files are allowed"

            # Check if file already exists
            file_path = self.source_dir / uploaded_file.name
            if file_path.exists():
                return False, f"{uploaded_file.name} already exists. Delete it first to re-upload."

            # Save file
            with open(file_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            file_size_mb = round(uploaded_file.size / (1024 * 1024), 2)

            return True, f"Uploaded {uploaded_file.name} ({file_size_mb} MB). Pipeline will process it within 60 seconds."

        except Exception as e:
            return False, f"Error uploading file: {str(e)}"

    def get_document_stats(self) -> Dict:
        """
        Get overall document statistics.

        Returns:
            Dictionary with stats
        """
        docs = self.list_documents()
        collection = self.get_collection()

        total_chunks = collection.count() if collection else 0
        total_size = sum(doc["size"] for doc in docs)

        return {
            "total_documents": len(docs),
            "indexed_documents": sum(1 for doc in docs if doc["indexed"]),
            "unindexed_documents": sum(1 for doc in docs if not doc["indexed"]),
            "total_chunks": total_chunks,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "total_pages": sum(doc["pages"] for doc in docs),
        }


def render_document_manager_ui(doc_manager: DocumentManager):
    """
    Render document management UI in Streamlit.

    Args:
        doc_manager: DocumentManager instance
    """
    st.markdown("### 📁 Document Management")

    # Stats
    stats = doc_manager.get_document_stats()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Documents", stats["total_documents"])
    with col2:
        st.metric("Indexed", stats["indexed_documents"])
    with col3:
        st.metric("Total Pages", stats["total_pages"])
    with col4:
        st.metric("Total Size", f"{stats['total_size_mb']} MB")

    # Upload section
    st.markdown("#### Upload Document")
    uploaded_file = st.file_uploader(
        "Choose a PDF file",
        type=['pdf'],
        help="Upload a PDF document to index",
        key="doc_uploader"
    )

    if uploaded_file is not None:
        if st.button("📤 Upload", key="upload_btn"):
            success, message = doc_manager.upload_document(uploaded_file)
            if success:
                st.success(message)
                st.info("⏱️ The Dagster pipeline will automatically process this document within 60 seconds.")
                st.rerun()
            else:
                st.error(message)

    st.markdown("---")

    # Document list
    st.markdown("#### Indexed Documents")

    documents = doc_manager.list_documents()

    if not documents:
        st.info("No documents found. Upload a PDF to get started.")
        return

    # Filter options
    col1, col2 = st.columns([2, 1])
    with col1:
        filter_option = st.selectbox(
            "Filter",
            ["All Documents", "Indexed Only", "Unindexed Only"],
            key="doc_filter"
        )
    with col2:
        sort_option = st.selectbox(
            "Sort by",
            ["Modified Date", "Name", "Size"],
            key="doc_sort"
        )

    # Apply filters
    if filter_option == "Indexed Only":
        documents = [d for d in documents if d["indexed"]]
    elif filter_option == "Unindexed Only":
        documents = [d for d in documents if not d["indexed"]]

    # Apply sorting
    if sort_option == "Name":
        documents.sort(key=lambda x: x["filename"])
    elif sort_option == "Size":
        documents.sort(key=lambda x: x["size"], reverse=True)

    # Display documents
    for doc in documents:
        with st.expander(f"📄 {doc['filename']}", expanded=False):
            col1, col2 = st.columns([3, 1])

            with col1:
                st.markdown(f"""
                **Status:** {'✅ Indexed' if doc['indexed'] else '⏳ Pending'}
                **Size:** {doc['size_mb']} MB
                **Modified:** {doc['modified'].strftime('%Y-%m-%d %H:%M')}
                """)

                if doc['indexed']:
                    st.markdown(f"""
                    **Pages:** {doc['pages']}
                    **Chunks:** {doc['chunks']}
                    **Sections:** {doc['sections']}
                    """)

            with col2:
                if st.button("🗑️ Delete", key=f"delete_{doc['filename']}"):
                    success, message = doc_manager.delete_document(doc['filename'])
                    if success:
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)

                # Download button (if file exists)
                file_path = Path(doc['path'])
                if file_path.exists():
                    with open(file_path, 'rb') as f:
                        st.download_button(
                            label="📥 Download",
                            data=f.read(),
                            file_name=doc['filename'],
                            mime="application/pdf",
                            key=f"download_{doc['filename']}"
                        )
