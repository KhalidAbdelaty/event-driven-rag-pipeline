"""
Advanced Features Module
Multi-document filtering, confidence scores, export functionality
"""

import streamlit as st
from typing import List, Dict, Optional
import json
from pathlib import Path
from datetime import datetime
import io


class DocumentFilter:
    """Handles multi-document filtering for queries."""

    @staticmethod
    def get_available_documents(collection) -> List[str]:
        """
        Get list of available documents in the collection.

        Args:
            collection: ChromaDB collection

        Returns:
            List of document filenames
        """
        if not collection:
            return []

        try:
            results = collection.get(include=["metadatas"])
            sources = set()

            for meta in results["metadatas"]:
                source = meta.get("source")
                if source:
                    sources.add(source)

            return sorted(list(sources))

        except Exception:
            return []

    @staticmethod
    def filter_by_documents(
        collection,
        query: str,
        k: int,
        document_filters: Optional[List[str]] = None
    ) -> tuple:
        """
        Query with document filtering.

        Args:
            collection: ChromaDB collection
            query: User query
            k: Number of results
            document_filters: List of document names to filter by (None = all)

        Returns:
            Tuple of (documents, metadatas, distances)
        """
        if not collection:
            return [], [], []

        # Build where clause for filtering
        where_clause = None
        if document_filters:
            if len(document_filters) == 1:
                where_clause = {"source": document_filters[0]}
            else:
                where_clause = {"source": {"$in": document_filters}}

        # Perform query with filter
        try:
            results = collection.query(
                query_texts=[query],
                n_results=k,
                where=where_clause
            )

            return (
                results["documents"][0],
                results["metadatas"][0],
                results.get("distances", [[]])[0]
            )

        except Exception as e:
            st.error(f"Error filtering documents: {e}")
            return [], [], []


class ConfidenceScorer:
    """Calculates confidence scores for RAG answers."""

    @staticmethod
    def calculate_confidence(
        distances: List[float],
        num_results: int,
        answer_length: int
    ) -> Dict:
        """
        Calculate confidence score for an answer.

        Args:
            distances: Distance scores from vector search (lower = more similar)
            num_results: Number of results retrieved
            answer_length: Length of generated answer

        Returns:
            Dictionary with confidence metrics
        """
        if not distances or not num_results:
            return {
                "overall_confidence": 0.0,
                "retrieval_confidence": 0.0,
                "relevance_confidence": 0.0,
                "completeness_confidence": 0.0,
                "confidence_level": "very_low"
            }

        # Retrieval confidence (based on how many results found vs requested)
        retrieval_conf = min(num_results / 5, 1.0)  # 5 is ideal

        # Relevance confidence (based on similarity scores)
        # Lower distances = higher confidence (invert and normalize)
        if distances:
            avg_distance = sum(distances) / len(distances)
            # Typical distances range from 0 to 2, normalize to 0-1
            relevance_conf = max(0, 1.0 - (avg_distance / 2.0))
        else:
            relevance_conf = 0.0

        # Completeness confidence (based on answer length)
        # Assume good answers are 50-500 characters
        if answer_length < 50:
            completeness_conf = answer_length / 50
        elif answer_length > 500:
            completeness_conf = max(0.7, 500 / answer_length)
        else:
            completeness_conf = 1.0

        # Overall confidence (weighted average)
        overall_conf = (
            0.4 * retrieval_conf +
            0.4 * relevance_conf +
            0.2 * completeness_conf
        )

        # Categorize confidence level
        if overall_conf >= 0.8:
            level = "very_high"
        elif overall_conf >= 0.6:
            level = "high"
        elif overall_conf >= 0.4:
            level = "medium"
        elif overall_conf >= 0.2:
            level = "low"
        else:
            level = "very_low"

        return {
            "overall_confidence": round(overall_conf, 2),
            "retrieval_confidence": round(retrieval_conf, 2),
            "relevance_confidence": round(relevance_conf, 2),
            "completeness_confidence": round(completeness_conf, 2),
            "confidence_level": level
        }

    @staticmethod
    def get_confidence_color(confidence: float) -> str:
        """Get color for confidence level."""
        if confidence >= 0.8:
            return "#22c55e"  # Green
        elif confidence >= 0.6:
            return "#84cc16"  # Lime
        elif confidence >= 0.4:
            return "#eab308"  # Yellow
        elif confidence >= 0.2:
            return "#f97316"  # Orange
        else:
            return "#ef4444"  # Red


class ExportManager:
    """Handles exporting chat history and results."""

    @staticmethod
    def export_to_json(messages: List[Dict]) -> str:
        """
        Export chat history to JSON.

        Args:
            messages: List of message dictionaries

        Returns:
            JSON string
        """
        export_data = {
            "exported_at": datetime.now().isoformat(),
            "total_messages": len(messages),
            "messages": messages
        }

        return json.dumps(export_data, indent=2)

    @staticmethod
    def export_to_markdown(messages: List[Dict]) -> str:
        """
        Export chat history to Markdown.

        Args:
            messages: List of message dictionaries

        Returns:
            Markdown string
        """
        lines = [
            "# Knowledge Assistant Chat Export",
            f"\n**Exported:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Total Messages:** {len(messages)}",
            "\n---\n"
        ]

        for i, msg in enumerate(messages, 1):
            role = msg.get("role", "unknown")
            content = msg.get("content", "")

            if role == "user":
                lines.append(f"\n## Query {i // 2 + 1}\n")
                lines.append(f"**Q:** {content}\n")
            else:  # assistant
                lines.append(f"**A:** {content}\n")

                # Add sources if available
                sources = msg.get("sources", [])
                if sources:
                    pages = sorted(set(str(s.get("page", "?")) for s in sources))
                    lines.append(f"\n*Sources: Pages {', '.join(pages)}*\n")

                # Add latency if available
                latency = msg.get("latency")
                if latency:
                    lines.append(f"*Response time: {latency:.2f}s*\n")

                lines.append("\n---\n")

        return "\n".join(lines)

    @staticmethod
    def export_single_qa(query: str, answer: str, sources: List[Dict]) -> Dict:
        """
        Export a single Q&A pair.

        Args:
            query: User query
            answer: Assistant answer
            sources: Source documents

        Returns:
            Dictionary with Q&A data
        """
        return {
            "query": query,
            "answer": answer,
            "sources": [
                {
                    "page": s.get("page"),
                    "file": s.get("file"),
                    "section": s.get("section")
                }
                for s in sources
            ],
            "exported_at": datetime.now().isoformat()
        }


def render_confidence_score(confidence: Dict):
    """
    Render confidence score UI.

    Args:
        confidence: Confidence dictionary from ConfidenceScorer
    """
    overall = confidence.get("overall_confidence", 0)
    level = confidence.get("confidence_level", "unknown")

    # Color based on confidence
    color = ConfidenceScorer.get_confidence_color(overall)

    # Render with styled HTML
    st.markdown(f"""
    <div style="
        background: #18181b;
        border: 1px solid #27272a;
        border-left: 4px solid {color};
        border-radius: 6px;
        padding: 0.75rem;
        margin-top: 0.5rem;
    ">
        <div style="color: #71717a; font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.5rem;">
            Answer Confidence
        </div>
        <div style="display: flex; align-items: center; gap: 0.75rem;">
            <div style="
                background: {color};
                color: #09090b;
                font-weight: 600;
                font-size: 1.2rem;
                padding: 0.25rem 0.75rem;
                border-radius: 4px;
            ">
                {int(overall * 100)}%
            </div>
            <div style="color: #a1a1aa; font-size: 0.85rem;">
                {level.replace('_', ' ').title()}
            </div>
        </div>

        <div style="margin-top: 0.75rem; font-size: 0.75rem; color: #71717a;">
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                <span>Retrieval:</span>
                <span>{int(confidence.get('retrieval_confidence', 0) * 100)}%</span>
            </div>
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                <span>Relevance:</span>
                <span>{int(confidence.get('relevance_confidence', 0) * 100)}%</span>
            </div>
            <div style="display: flex; justify-content: space-between;">
                <span>Completeness:</span>
                <span>{int(confidence.get('completeness_confidence', 0) * 100)}%</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_export_buttons(messages: List[Dict]):
    """
    Render export functionality buttons.

    Args:
        messages: List of chat messages
    """
    if not messages:
        return

    st.markdown("---")
    st.markdown("#### 📥 Export Chat History")

    col1, col2 = st.columns(2)

    with col1:
        # Export to JSON
        json_export = ExportManager.export_to_json(messages)
        st.download_button(
            label="📄 Export as JSON",
            data=json_export,
            file_name=f"chat_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            key="export_json"
        )

    with col2:
        # Export to Markdown
        md_export = ExportManager.export_to_markdown(messages)
        st.download_button(
            label="📝 Export as Markdown",
            data=md_export,
            file_name=f"chat_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
            mime="text/markdown",
            key="export_md"
        )
