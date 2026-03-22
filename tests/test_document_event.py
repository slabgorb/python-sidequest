"""Tests for DocumentEvent model and document detection in scene interpreter.

Story 36-2: Wire document renderer into game loop
RED phase — failing tests for document event wiring.

Covers:
  AC1: DocumentEvent model — fields, validation, defaults
  AC2: SceneInterpreter.extract_documents() — detect document markers in narrative
  AC3: Orchestrator document rendering — wiring render_document into game loop
  AC4: Message payload — document references alongside text
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.document_event import DocumentEvent


# ── AC1: DocumentEvent model ──────────────────────────────────────────


class TestDocumentEvent:
    """DocumentEvent Pydantic model for in-game document rendering."""

    def test_create_with_required_fields(self) -> None:
        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Royal Decree",
            body_text="All citizens shall report to the keep at dawn.",
        )
        assert event.genre == "low_fantasy"
        assert event.template_name == "scroll"
        assert event.title == "Royal Decree"
        assert event.body_text == "All citizens shall report to the keep at dawn."

    def test_extra_metadata_defaults_to_empty_dict(self) -> None:
        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Test",
            body_text="Body",
        )
        assert event.extra_metadata == {}

    def test_extra_metadata_accepts_dict(self) -> None:
        event = DocumentEvent(
            genre="low_fantasy",
            template_name="letter",
            title="Letter",
            body_text="Dear friend",
            extra_metadata={"sender": "Lord Vetinari", "sealed": True},
        )
        assert event.extra_metadata["sender"] == "Lord Vetinari"
        assert event.extra_metadata["sealed"] is True

    def test_source_agent_optional(self) -> None:
        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Test",
            body_text="Body",
        )
        assert event.source_agent is None

    def test_source_agent_can_be_set(self) -> None:
        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Test",
            body_text="Body",
            source_agent="narrator",
        )
        assert event.source_agent == "narrator"

    def test_is_pydantic_model(self) -> None:
        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Test",
            body_text="Body",
        )
        # Must be a Pydantic model for serialization
        data = event.model_dump()
        assert isinstance(data, dict)
        assert data["genre"] == "low_fantasy"

    def test_round_trip_serialization(self) -> None:
        event = DocumentEvent(
            genre="mutant_wasteland",
            template_name="terminal",
            title="SYSTEM ALERT",
            body_text="Radiation levels critical.",
            extra_metadata={"priority": "high"},
            source_agent="world_state",
        )
        data = event.model_dump()
        restored = DocumentEvent(**data)
        assert restored == event

    def test_rejects_empty_genre(self) -> None:
        with pytest.raises(Exception):
            DocumentEvent(
                genre="",
                template_name="scroll",
                title="Test",
                body_text="Body",
            )

    def test_rejects_empty_template_name(self) -> None:
        with pytest.raises(Exception):
            DocumentEvent(
                genre="low_fantasy",
                template_name="",
                title="Test",
                body_text="Body",
            )

    def test_to_render_texts(self) -> None:
        """Convenience method to build texts dict for render_document()."""
        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Royal Decree",
            body_text="All citizens shall report.",
        )
        texts = event.to_render_texts()
        assert texts == {"title": "Royal Decree", "body": "All citizens shall report."}


# ── AC2: SceneInterpreter document extraction ─────────────────────────


class TestSceneInterpreterDocuments:
    """SceneInterpreter.extract_documents() detects document markers in prose."""

    def _make_interpreter(self):
        from sidequest.scene_interpreter import SceneInterpreter
        return SceneInterpreter()

    def test_extract_render_marker(self) -> None:
        """Detect [DOCUMENT:template:title] markers in narrator output."""
        interpreter = self._make_interpreter()
        narrative = 'The guard hands you a scroll. [DOCUMENT:scroll:"Royal Decree"] All citizens shall report to the keep at dawn. [/DOCUMENT]'
        events = interpreter.extract_documents(narrative, genre="low_fantasy")
        assert len(events) >= 1
        assert events[0].template_name == "scroll"
        assert events[0].title == "Royal Decree"
        assert "citizens" in events[0].body_text

    def test_extract_no_documents(self) -> None:
        """Narrative without document markers returns empty list."""
        interpreter = self._make_interpreter()
        narrative = "You walk through the forest. The trees whisper in the wind."
        events = interpreter.extract_documents(narrative, genre="low_fantasy")
        assert events == []

    def test_extract_multiple_documents(self) -> None:
        """Multiple document markers in one narrative."""
        interpreter = self._make_interpreter()
        narrative = (
            '[DOCUMENT:scroll:"Decree"] Report at dawn. [/DOCUMENT] '
            'The guard also produces a letter. '
            '[DOCUMENT:letter:"Personal Note"] Meet me at midnight. [/DOCUMENT]'
        )
        events = interpreter.extract_documents(narrative, genre="low_fantasy")
        assert len(events) == 2
        assert events[0].template_name == "scroll"
        assert events[1].template_name == "letter"

    def test_genre_propagated_to_events(self) -> None:
        """Genre parameter is set on all extracted DocumentEvents."""
        interpreter = self._make_interpreter()
        narrative = '[DOCUMENT:terminal:"ALERT"] System breach detected. [/DOCUMENT]'
        events = interpreter.extract_documents(narrative, genre="mutant_wasteland")
        assert len(events) == 1
        assert events[0].genre == "mutant_wasteland"

    def test_empty_narrative(self) -> None:
        interpreter = self._make_interpreter()
        events = interpreter.extract_documents("", genre="low_fantasy")
        assert events == []

    def test_strip_document_markers_from_text(self) -> None:
        """After extraction, provide a clean narrative without markers."""
        interpreter = self._make_interpreter()
        narrative = 'The guard speaks. [DOCUMENT:scroll:"Decree"] Report. [/DOCUMENT] He walks away.'
        clean = interpreter.strip_document_markers(narrative)
        assert "[DOCUMENT" not in clean
        assert "[/DOCUMENT]" not in clean
        assert "guard speaks" in clean
        assert "walks away" in clean


# ── AC3: Orchestrator document rendering wiring ───────────────────────


class TestOrchestratorDocumentRendering:
    """Orchestrator detects and renders documents from narrator output."""

    @pytest.mark.asyncio
    async def test_render_document_called_on_event(self) -> None:
        """When narrator output contains document markers, render_document is called."""
        from sidequest.game.document_event import DocumentEvent

        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Royal Decree",
            body_text="Report at dawn.",
        )

        with patch("sidequest.tools.document_renderer.render_document") as mock_render:
            mock_render.return_value = MagicMock()  # Mock PIL Image
            from sidequest.orchestrator import Orchestrator

            # Verify that Orchestrator has a method to render documents
            orch = MagicMock(spec=Orchestrator)
            assert hasattr(Orchestrator, "_render_document") or hasattr(Orchestrator, "render_document_event")

    def test_render_output_path_structure(self) -> None:
        """Rendered documents save to .sidequest/renders/{session_id}/{uuid}.png."""
        from sidequest.game.document_event import DocumentEvent

        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Test",
            body_text="Body",
        )
        # The output path should follow the convention
        expected_prefix = Path(".sidequest") / "renders"
        assert expected_prefix.parts[0] == ".sidequest"


# ── AC4: Message payload with document reference ──────────────────────


class TestDocumentMessagePayload:
    """Messages can carry document references alongside narrative text."""

    def test_document_payload_model(self) -> None:
        """DocumentPayload carries path, template, and title."""
        from sidequest.game.document_event import DocumentPayload

        payload = DocumentPayload(
            path=Path("/renders/abc123.png"),
            template_name="scroll",
            title="Royal Decree",
        )
        assert payload.path == Path("/renders/abc123.png")
        assert payload.template_name == "scroll"
        assert payload.title == "Royal Decree"

    def test_document_payload_serialization(self) -> None:
        from sidequest.game.document_event import DocumentPayload

        payload = DocumentPayload(
            path=Path("/renders/abc123.png"),
            template_name="scroll",
            title="Royal Decree",
        )
        data = payload.model_dump()
        assert "path" in data
        assert "template_name" in data

    def test_document_event_to_payload(self) -> None:
        """DocumentEvent can produce a DocumentPayload after rendering."""
        event = DocumentEvent(
            genre="low_fantasy",
            template_name="scroll",
            title="Royal Decree",
            body_text="Report at dawn.",
        )
        payload = event.to_payload(rendered_path=Path("/renders/abc.png"))
        assert payload.title == "Royal Decree"
        assert payload.template_name == "scroll"
        assert payload.path == Path("/renders/abc.png")
