"""
Conversational Memory System
Maintains context across multiple turns for better Q&A
"""

from typing import List, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime
import json


@dataclass
class ConversationTurn:
    """Represents a single turn in a conversation."""
    query: str
    answer: str
    sources: List[Dict]
    timestamp: datetime = field(default_factory=datetime.now)
    latency: float = 0.0

    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "query": self.query,
            "answer": self.answer,
            "sources": self.sources,
            "timestamp": self.timestamp.isoformat(),
            "latency": self.latency
        }


class ConversationMemory:
    """
    Manages conversation history and context.
    Provides context-aware query reformulation.
    """

    def __init__(self, max_turns: int = 5):
        """
        Initialize conversation memory.

        Args:
            max_turns: Maximum number of turns to keep in memory
        """
        self.max_turns = max_turns
        self.turns: List[ConversationTurn] = []
        self.current_topic: Optional[str] = None

    def add_turn(self, query: str, answer: str, sources: List[Dict], latency: float = 0.0):
        """
        Add a conversation turn to memory.

        Args:
            query: User query
            answer: Assistant answer
            sources: Source documents
            latency: Response latency
        """
        turn = ConversationTurn(
            query=query,
            answer=answer,
            sources=sources,
            latency=latency
        )

        self.turns.append(turn)

        # Keep only last N turns
        if len(self.turns) > self.max_turns:
            self.turns = self.turns[-self.max_turns:]

        # Update current topic (basic keyword extraction from last query)
        self._update_topic(query)

    def _update_topic(self, query: str):
        """Extract and update current conversation topic."""
        # Simple topic extraction - can be improved with NLP
        keywords = ["revenue", "risk", "profit", "business", "financial",
                   "market", "growth", "segment", "data center", "gaming"]

        query_lower = query.lower()
        for keyword in keywords:
            if keyword in query_lower:
                self.current_topic = keyword
                return

    def get_context_for_query(self, current_query: str, num_turns: int = 3) -> str:
        """
        Build context string from recent conversation history.

        Args:
            current_query: Current user query
            num_turns: Number of recent turns to include

        Returns:
            Formatted context string
        """
        if not self.turns:
            return ""

        recent_turns = self.turns[-num_turns:]
        context_parts = []

        for i, turn in enumerate(recent_turns, 1):
            context_parts.append(f"Previous Q{i}: {turn.query}")
            # Include brief answer context (first 100 chars)
            answer_preview = turn.answer[:100] + "..." if len(turn.answer) > 100 else turn.answer
            context_parts.append(f"Previous A{i}: {answer_preview}")

        return "\n".join(context_parts)

    def reformulate_query(self, current_query: str) -> str:
        """
        Reformulate query with conversational context if needed.

        Args:
            current_query: Current user query

        Returns:
            Potentially reformulated query
        """
        # Check if query contains pronouns or references
        pronouns = ["it", "this", "that", "these", "those", "they", "them"]
        question_words = ["what", "how", "why", "when", "where", "who"]

        query_lower = current_query.lower()

        # Check if query is a follow-up (contains pronouns or is very short)
        is_followup = (
            any(pronoun in query_lower.split() for pronoun in pronouns) or
            (len(current_query.split()) < 5 and
             any(qw in query_lower for qw in question_words))
        )

        if not is_followup or not self.turns:
            return current_query

        # Add context from last turn
        last_turn = self.turns[-1]

        # Extract key entities from last query
        last_query = last_turn.query

        # Simple reformulation: prepend topic context
        if self.current_topic:
            reformulated = f"Regarding {self.current_topic}, {current_query}"
        else:
            reformulated = f"Following up on '{last_query}', {current_query}"

        return reformulated

    def get_conversation_summary(self) -> Dict:
        """
        Get summary of current conversation.

        Returns:
            Dictionary with conversation stats
        """
        if not self.turns:
            return {
                "total_turns": 0,
                "current_topic": None,
                "avg_latency": 0,
                "total_sources": 0
            }

        all_sources = set()
        total_latency = 0

        for turn in self.turns:
            total_latency += turn.latency
            for source in turn.sources:
                all_sources.add(source.get("file", ""))

        return {
            "total_turns": len(self.turns),
            "current_topic": self.current_topic,
            "avg_latency": round(total_latency / len(self.turns), 2),
            "total_sources": len(all_sources),
            "sources_used": list(all_sources)
        }

    def export_conversation(self) -> str:
        """
        Export conversation to JSON.

        Returns:
            JSON string of conversation
        """
        return json.dumps(
            [turn.to_dict() for turn in self.turns],
            indent=2
        )

    def import_conversation(self, json_str: str):
        """
        Import conversation from JSON.

        Args:
            json_str: JSON string to import
        """
        data = json.loads(json_str)
        self.turns = []

        for item in data:
            turn = ConversationTurn(
                query=item["query"],
                answer=item["answer"],
                sources=item["sources"],
                timestamp=datetime.fromisoformat(item["timestamp"]),
                latency=item.get("latency", 0.0)
            )
            self.turns.append(turn)

    def clear(self):
        """Clear conversation history."""
        self.turns = []
        self.current_topic = None


def build_conversational_prompt(
    query: str,
    context: str,
    sources: List[Dict],
    conversation_memory: Optional[ConversationMemory] = None,
    detailed: bool = False
) -> str:
    """
    Build a conversational prompt with history.

    Args:
        query: Current user query
        context: Retrieved document context
        sources: Source documents
        conversation_memory: Conversation memory (optional)
        detailed: Whether to request detailed answer

    Returns:
        Formatted prompt string
    """
    page_list = ", ".join([f"Page {s['page']}" for s in sources[:5]])
    style = "Provide a detailed answer with specific facts and figures." if detailed else "Be concise. Use bullet points for lists."

    # Base prompt
    prompt_parts = ["You are a precise assistant. Answer using ONLY the context below."]

    # Add conversation history if available
    if conversation_memory and conversation_memory.turns:
        conv_context = conversation_memory.get_context_for_query(query, num_turns=2)
        if conv_context:
            prompt_parts.append(f"\nCONVERSATION HISTORY:\n{conv_context}")

    # Add current context
    prompt_parts.append(f"\nCONTEXT (from {page_list}):\n{context}")

    # Add question
    prompt_parts.append(f"\nQUESTION: {query}")

    # Add instructions
    prompt_parts.append(f"""
INSTRUCTIONS:
- {style}
- Consider the conversation history when answering
- If this is a follow-up question, reference previous context
- DO NOT mention page numbers - sources are shown separately
- Use exact figures from the context
- If not found, say "This information is not in the provided documents"
""")

    return "\n".join(prompt_parts)
