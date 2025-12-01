"""
Unit tests for conversational memory system
"""

import pytest
from datetime import datetime
from streamlit_app.conversation import (
    ConversationTurn,
    ConversationMemory,
    build_conversational_prompt
)


class TestConversationTurn:
    """Tests for ConversationTurn."""

    def test_create_turn(self):
        """Test creating a conversation turn."""
        turn = ConversationTurn(
            query="What is the revenue?",
            answer="$100 million",
            sources=[{"page": 15, "file": "report.pdf"}],
            latency=1.2
        )

        assert turn.query == "What is the revenue?"
        assert turn.answer == "$100 million"
        assert len(turn.sources) == 1
        assert turn.latency == 1.2
        assert isinstance(turn.timestamp, datetime)

    def test_turn_to_dict(self):
        """Test converting turn to dictionary."""
        turn = ConversationTurn(
            query="Test query",
            answer="Test answer",
            sources=[],
            latency=0.5
        )

        data = turn.to_dict()

        assert isinstance(data, dict)
        assert data["query"] == "Test query"
        assert data["answer"] == "Test answer"
        assert "timestamp" in data
        assert data["latency"] == 0.5


class TestConversationMemory:
    """Tests for ConversationMemory."""

    def test_initialization(self):
        """Test memory initialization."""
        memory = ConversationMemory(max_turns=5)

        assert memory.max_turns == 5
        assert len(memory.turns) == 0
        assert memory.current_topic is None

    def test_add_turn(self):
        """Test adding a turn to memory."""
        memory = ConversationMemory()

        memory.add_turn(
            query="What is the revenue?",
            answer="$100 million",
            sources=[{"page": 15}],
            latency=1.0
        )

        assert len(memory.turns) == 1
        assert memory.turns[0].query == "What is the revenue?"

    def test_max_turns_limit(self):
        """Test that memory keeps only max_turns."""
        memory = ConversationMemory(max_turns=3)

        # Add 5 turns
        for i in range(5):
            memory.add_turn(
                query=f"Query {i}",
                answer=f"Answer {i}",
                sources=[],
                latency=0.5
            )

        # Should only keep last 3
        assert len(memory.turns) == 3
        assert memory.turns[0].query == "Query 2"
        assert memory.turns[-1].query == "Query 4"

    def test_topic_extraction(self):
        """Test topic extraction from queries."""
        memory = ConversationMemory()

        memory.add_turn(
            query="What was the revenue in Q4?",
            answer="$50 million",
            sources=[],
            latency=0.5
        )

        assert memory.current_topic == "revenue"

        memory.add_turn(
            query="What are the main risk factors?",
            answer="Market volatility...",
            sources=[],
            latency=0.5
        )

        assert memory.current_topic == "risk"

    def test_get_context_for_query(self):
        """Test getting context from conversation history."""
        memory = ConversationMemory()

        memory.add_turn("First question", "First answer", [], 0.5)
        memory.add_turn("Second question", "Second answer", [], 0.5)
        memory.add_turn("Third question", "Third answer", [], 0.5)

        context = memory.get_context_for_query("Current question", num_turns=2)

        assert "Second question" in context
        assert "Third question" in context
        assert "First question" not in context  # Too old

    def test_reformulate_query_followup(self):
        """Test query reformulation for follow-ups."""
        memory = ConversationMemory()

        memory.add_turn(
            "What was the revenue in 2024?",
            "$100 million",
            [],
            0.5
        )

        # Follow-up with pronoun
        reformulated = memory.reformulate_query("What about it in 2023?")

        assert "revenue" in reformulated.lower() or "2024" in reformulated

    def test_reformulate_query_standalone(self):
        """Test that standalone queries aren't reformulated."""
        memory = ConversationMemory()

        query = "What was the total revenue in fiscal year 2024?"
        reformulated = memory.reformulate_query(query)

        # Standalone query should be unchanged
        assert reformulated == query

    def test_conversation_summary(self):
        """Test getting conversation summary."""
        memory = ConversationMemory()

        memory.add_turn("Q1", "A1", [{"file": "doc1.pdf"}], 1.0)
        memory.add_turn("Q2", "A2", [{"file": "doc1.pdf"}, {"file": "doc2.pdf"}], 1.5)

        summary = memory.get_conversation_summary()

        assert summary["total_turns"] == 2
        assert summary["avg_latency"] == 1.25
        assert summary["total_sources"] == 2
        assert "doc1.pdf" in summary["sources_used"]
        assert "doc2.pdf" in summary["sources_used"]

    def test_export_import_conversation(self):
        """Test exporting and importing conversation."""
        memory = ConversationMemory()

        memory.add_turn("Question 1", "Answer 1", [{"page": 1}], 0.5)
        memory.add_turn("Question 2", "Answer 2", [{"page": 2}], 0.7)

        # Export
        exported = memory.export_conversation()
        assert isinstance(exported, str)
        assert "Question 1" in exported

        # Import into new memory
        new_memory = ConversationMemory()
        new_memory.import_conversation(exported)

        assert len(new_memory.turns) == 2
        assert new_memory.turns[0].query == "Question 1"
        assert new_memory.turns[1].query == "Question 2"

    def test_clear_memory(self):
        """Test clearing conversation memory."""
        memory = ConversationMemory()

        memory.add_turn("Q", "A", [], 0.5)
        memory.current_topic = "revenue"

        assert len(memory.turns) > 0
        assert memory.current_topic is not None

        memory.clear()

        assert len(memory.turns) == 0
        assert memory.current_topic is None


class TestBuildConversationalPrompt:
    """Tests for building conversational prompts."""

    def test_prompt_without_memory(self):
        """Test building prompt without conversation memory."""
        prompt = build_conversational_prompt(
            query="What is the revenue?",
            context="The revenue was $100 million.",
            sources=[{"page": 15, "file": "report.pdf"}],
            conversation_memory=None,
            detailed=False
        )

        assert "What is the revenue?" in prompt
        assert "The revenue was $100 million" in prompt
        assert "Page 15" in prompt
        assert "Be concise" in prompt

    def test_prompt_with_memory(self):
        """Test building prompt with conversation memory."""
        memory = ConversationMemory()
        memory.add_turn(
            "What was the revenue in 2024?",
            "$100 million",
            [{"page": 15}],
            0.5
        )

        prompt = build_conversational_prompt(
            query="What about 2023?",
            context="The 2023 revenue was $80 million.",
            sources=[{"page": 16, "file": "report.pdf"}],
            conversation_memory=memory,
            detailed=False
        )

        assert "CONVERSATION HISTORY" in prompt
        assert "What was the revenue in 2024?" in prompt
        assert "What about 2023?" in prompt

    def test_prompt_detailed_mode(self):
        """Test building detailed prompt."""
        prompt = build_conversational_prompt(
            query="Explain the revenue breakdown",
            context="Revenue by segment...",
            sources=[{"page": 20, "file": "report.pdf"}],
            conversation_memory=None,
            detailed=True
        )

        assert "detailed answer" in prompt.lower()
        assert "specific facts and figures" in prompt.lower()
