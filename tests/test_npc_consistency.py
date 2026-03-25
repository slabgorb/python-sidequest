"""Tests for Pingpong #32: NPC gender/pronoun and appearance consistency.

Root cause: NPC model has no pronouns or appearance field. The narrator
assigns gender freely each turn, and the description field gets overwritten
on every world_state upsert — losing initial physical traits like gender.

Fix:
  - Add `pronouns` and `appearance` fields to NPC model
  - Set on first creation, never overwrite on upsert
  - World state prompt instructs agent to capture these on NPC introduction
"""

from __future__ import annotations

import pytest

from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState


# ===========================================================================
# NPC model fields
# ===========================================================================


class TestNPCModelFields:
    """NPC model must have pronouns and appearance fields."""

    def test_npc_has_pronouns_field(self):
        """NPC model must have a pronouns field."""
        npc = NPC(name="Krel", role="trader")
        assert hasattr(npc, "pronouns")

    def test_npc_pronouns_defaults_empty(self):
        """Pronouns default to empty string when not provided."""
        npc = NPC(name="Krel", role="trader")
        assert npc.pronouns == ""

    def test_npc_pronouns_set_on_creation(self):
        """Pronouns can be set on creation."""
        npc = NPC(name="Krel", role="trader", pronouns="she/her")
        assert npc.pronouns == "she/her"

    def test_npc_has_appearance_field(self):
        """NPC model must have an appearance field for locked physical traits."""
        npc = NPC(name="Krel", role="trader")
        assert hasattr(npc, "appearance")

    def test_npc_appearance_defaults_empty(self):
        """Appearance defaults to empty string."""
        npc = NPC(name="Krel", role="trader")
        assert npc.appearance == ""

    def test_npc_appearance_set_on_creation(self):
        """Appearance can be set on creation."""
        npc = NPC(
            name="Krel", role="trader",
            appearance="Compact woman, three arms — two original, one salvaged prosthetic",
        )
        assert "three arms" in npc.appearance


# ===========================================================================
# NPC upsert — locked fields
# ===========================================================================


class TestNPCUpsertLockedFields:
    """Pronouns and appearance must survive NPC upserts in apply_patch."""

    def _make_state_with_npc(
        self, name: str = "Krel", pronouns: str = "she/her",
        appearance: str = "Compact woman with three arms",
    ) -> GameState:
        state = GameState()
        npc = NPC(
            id=name.lower(),
            name=name,
            role="trader",
            pronouns=pronouns,
            appearance=appearance,
            description="Initial description",
        )
        state.npc_registry.add(npc)
        return state

    def test_pronouns_not_overwritten_on_upsert(self):
        """Upsert must NOT overwrite pronouns once set."""
        state = self._make_state_with_npc(pronouns="she/her")

        # World state agent sends an update without pronouns
        patch = {
            "npcs_present": [{
                "id": "krel",
                "name": "Krel",
                "role": "trader",
                "description": "Updated description after re-encounter",
                "location": "behind the counter",
            }],
        }
        state.apply_patch(patch)

        npc = state.npc_registry.get("krel")
        assert npc.pronouns == "she/her"

    def test_pronouns_not_overwritten_even_if_sent(self):
        """Upsert must NOT overwrite pronouns even if the patch sends new ones."""
        state = self._make_state_with_npc(pronouns="she/her")

        # World state agent tries to change pronouns
        patch = {
            "npcs_present": [{
                "id": "krel",
                "name": "Krel",
                "role": "trader",
                "pronouns": "he/him",  # Narrator drifted — should be ignored
            }],
        }
        state.apply_patch(patch)

        npc = state.npc_registry.get("krel")
        assert npc.pronouns == "she/her"

    def test_appearance_not_overwritten_on_upsert(self):
        """Upsert must NOT overwrite appearance once set."""
        state = self._make_state_with_npc(
            appearance="Compact woman with three arms",
        )

        patch = {
            "npcs_present": [{
                "id": "krel",
                "name": "Krel",
                "role": "trader",
                "appearance": "Tall figure with prosthetic arm",  # Should be ignored
            }],
        }
        state.apply_patch(patch)

        npc = state.npc_registry.get("krel")
        assert "three arms" in npc.appearance

    def test_description_still_updates(self):
        """Description field should still update on upsert (it's not locked)."""
        state = self._make_state_with_npc()

        patch = {
            "npcs_present": [{
                "id": "krel",
                "name": "Krel",
                "role": "trader",
                "description": "Now tinkering with a valve assembly",
            }],
        }
        state.apply_patch(patch)

        npc = state.npc_registry.get("krel")
        assert npc.description == "Now tinkering with a valve assembly"

    def test_pronouns_set_on_first_creation_via_patch(self):
        """When a new NPC is created via patch, pronouns should be captured."""
        state = GameState()

        patch = {
            "npcs_present": [{
                "name": "Mira",
                "role": "glassboat operator",
                "pronouns": "she/her",
                "appearance": "Cold eyes, calloused hands from rope work",
                "description": "Coiling rope on the yellow hull",
            }],
        }
        state.apply_patch(patch)

        npc = next(n for n in state.npc_registry.npcs if n.name == "Mira")
        assert npc.pronouns == "she/her"
        assert "calloused hands" in npc.appearance

    def test_location_still_updates(self):
        """Location field should still update on upsert (it's not locked)."""
        state = self._make_state_with_npc()

        patch = {
            "npcs_present": [{
                "id": "krel",
                "name": "Krel",
                "role": "trader",
                "location": "the dock",
            }],
        }
        state.apply_patch(patch)

        npc = state.npc_registry.get("krel")
        assert npc.location == "the dock"


# ===========================================================================
# World state prompt
# ===========================================================================


class TestWorldStatePromptNPCFields:
    """World state prompt must instruct the agent to capture NPC pronouns."""

    def test_prompt_mentions_pronouns(self):
        """WORLD_STATE_SYSTEM_PROMPT must mention pronouns for NPCs."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "pronouns" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_appearance(self):
        """WORLD_STATE_SYSTEM_PROMPT must mention appearance for NPCs."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "appearance" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_npcs_present_example_includes_pronouns(self):
        """The npcs_present JSON example must show pronouns field."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        # Find the npcs_present example block
        assert '"pronouns"' in WORLD_STATE_SYSTEM_PROMPT


# ===========================================================================
# NPC context for narrator — pronouns in context output
# ===========================================================================


class TestNPCContextIncludesPronouns:
    """NPC context formatted for agents must include pronouns."""

    def test_format_world_state_context_includes_npc_pronouns(self):
        """format_world_state_context must show NPC pronouns."""
        from sidequest.agents.world_state import format_world_state_context

        state = GameState()
        npc = NPC(
            id="krel", name="Krel", role="trader",
            pronouns="she/her",
            appearance="Compact woman with three arms",
        )
        state.npc_registry.add(npc)

        context = format_world_state_context(state)
        assert "she/her" in context
