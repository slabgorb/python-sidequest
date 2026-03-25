"""Game state — the single source of truth for the current session."""

from __future__ import annotations

import enum
import hashlib
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field

from sidequest.game.character import Character
from sidequest.lore.worker import LoreIndexWorker
from sidequest.game.chase import ChaseState
from sidequest.game.combat_models import ActiveEffect, Enemy
from sidequest.game.consequence import GenieWish
from sidequest.game.narrative_character import Relationship
from sidequest.game.narrative_models import NarrativeEntry
from sidequest.game.npc import NPCRegistry
from sidequest.genre.models import AxisValue, InventoryPhilosophy
from sidequest.scenario.belief import BeliefState
from sidequest.scenario.engine import ScenarioAssignment

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# NPC attitude coercion — maps freeform LLM strings to disposition values
# ---------------------------------------------------------------------------
_POSITIVE_ATTITUDES = frozenset({
    "friendly", "warm", "trusting", "grateful", "amused", "welcoming",
    "loyal", "affectionate", "enthusiastic", "admiring", "helpful",
})
_NEUTRAL_ATTITUDES = frozenset({
    "neutral", "watchful", "wary", "curious", "guarded", "cautious",
    "indifferent", "reserved", "pensive", "observant", "calm",
})
_NEGATIVE_ATTITUDES = frozenset({
    "hostile", "aggressive", "threatening", "angry", "suspicious",
    "distrustful", "contemptuous", "fearful", "resentful", "bitter",
    "hateful", "menacing", "scornful",
})
_SKIP_ATTITUDES = frozenset({"deceased", "dead"})


def _coerce_attitude(raw: str) -> int | None:
    """Map a freeform NPC attitude string to a disposition value.

    Returns:
        15 for positive, 0 for neutral, -15 for negative,
        None for skip values (e.g. "deceased").
    """
    # Normalize: lowercase, strip whitespace
    normalised = raw.strip().lower()

    # Check skip values first
    if normalised in _SKIP_ATTITUDES:
        return None

    # For compound strings like "suspicious — concealing", check each word
    words = [w.strip() for w in normalised.replace("—", " ").replace("-", " ").split()]

    # Check exact match on full string first, then individual words
    for token in [normalised] + words:
        if token in _POSITIVE_ATTITUDES:
            return 15
        if token in _NEGATIVE_ATTITUDES:
            return -15
        if token in _NEUTRAL_ATTITUDES:
            return 0

    # Fallback: unknown → neutral (don't drop)
    _log.info("Coerced unknown NPC attitude %r to neutral (0)", raw)
    return 0


class TropeStatus(str, enum.Enum):
    """Lifecycle states of a trope instance."""

    DORMANT = "dormant"
    ACTIVE = "active"
    PROGRESSING = "progressing"
    RESOLVED = "resolved"


class TropeState(BaseModel):
    """Runtime instance of a trope — tracks status, progression, and notes."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    trope_definition_id: str
    status: TropeStatus = TropeStatus.DORMANT
    progression: float = Field(default=0.0, ge=0.0, le=1.0)
    activated_at: datetime | None = None
    resolved_at: datetime | None = None
    notes: list[str] = Field(default_factory=list)
    fired_beats: list[float] = Field(default_factory=list)
    role_assignments: dict[str, str] = Field(default_factory=dict)


class CombatState(BaseModel):
    """Tracks active combat: initiative, actions, enemies."""

    in_combat: bool = False
    turn_order: list[str] = []
    current_turn: str = ""
    available_actions: list[str] = []
    enemies: list[Enemy] = []
    round_number: int = 0
    active_effects: list[ActiveEffect] = []
    drama_weight: float | None = None


def get_save_dir(genre_slug: str, world_slug: str = "default") -> Path:
    """Compute the save directory for a genre + world combination."""
    return Path.home() / ".sidequest" / "saves" / genre_slug / world_slug


class GameState(BaseModel):
    """Everything the agents need to know about the current game."""

    model_config = ConfigDict(validate_assignment=True, arbitrary_types_allowed=True)

    genre_slug: str = ""
    world_slug: str = ""
    characters: list[Character] = []
    npc_registry: NPCRegistry = NPCRegistry()
    location: str = ""
    time_of_day: str = ""
    quest_log: dict[str, str] = {}
    notes: list[str] = []
    narrative_log: list[NarrativeEntry] = []
    combat: CombatState = CombatState()
    chase: ChaseState = ChaseState()
    agent_sessions: dict[str, str] = {}
    atmosphere: str = ""
    points_of_interest: list[dict[str, Any]] = []
    active_stakes: str = ""
    lore_established: list[str] = []
    current_region: str = ""
    previous_region: str = ""
    discovered_regions: list[str] = Field(default_factory=list)
    discovered_routes: list[str] = Field(default_factory=list)
    active_tropes: list[TropeState] = Field(default_factory=list)
    genie_wishes: list[GenieWish] = Field(default_factory=list)
    last_saved_at: datetime | None = None
    axis_values: list[AxisValue] = Field(default_factory=list)
    inventory_philosophy: InventoryPhilosophy = Field(
        default_factory=lambda: InventoryPhilosophy(carry_limit=30)
    )
    scenario_assignment: ScenarioAssignment | None = None
    npc_beliefs: dict[str, "BeliefState"] = Field(default_factory=dict)
    lore_worker: LoreIndexWorker | None = Field(default=None, exclude=True)
    on_message: Callable | None = Field(default=None, exclude=True)

    def _find_trope(self, trope_definition_id: str) -> TropeState | None:
        """Find a non-resolved trope by definition id."""
        for t in self.active_tropes:
            if t.trope_definition_id == trope_definition_id and t.status != TropeStatus.RESOLVED:
                return t
        return None

    def activate_trope(self, trope_definition_id: str, *, notes: list[str] | None = None) -> TropeState:
        """Activate a trope, creating a new TropeState in active_tropes."""
        if self._find_trope(trope_definition_id) is not None:
            raise ValueError(f"Trope '{trope_definition_id}' is already active")
        ts = TropeState(
            trope_definition_id=trope_definition_id,
            status=TropeStatus.ACTIVE,
            activated_at=datetime.now(tz=timezone.utc),
            notes=notes or [],
        )
        self.active_tropes.append(ts)
        return ts

    def progress_trope(self, trope_definition_id: str, progression: float, *, note: str | None = None) -> TropeState:
        """Update a trope's progression value."""
        trope = self._find_trope(trope_definition_id)
        if trope is None:
            raise ValueError(f"Trope '{trope_definition_id}' is not active")
        if progression < 0.0 or progression > 1.0:
            raise ValueError(f"Progression must be between 0.0 and 1.0, got {progression}")
        trope.progression = progression
        trope.status = TropeStatus.PROGRESSING
        if note:
            trope.notes.append(note)
        return trope

    def resolve_trope(self, trope_definition_id: str, *, note: str | None = None) -> TropeState:
        """Mark a trope as resolved."""
        trope = self._find_trope(trope_definition_id)
        if trope is None:
            raise ValueError(f"Trope '{trope_definition_id}' is not active")
        trope.status = TropeStatus.RESOLVED
        trope.progression = 1.0
        trope.resolved_at = datetime.now(tz=timezone.utc)
        if note:
            trope.notes.append(note)
        return trope

    def get_active_tropes(self) -> list[TropeState]:
        """Return non-resolved, non-dormant tropes."""
        return [t for t in self.active_tropes if t.status not in (TropeStatus.RESOLVED, TropeStatus.DORMANT)]

    def get_tropes_by_status(self, status: TropeStatus) -> list[TropeState]:
        """Return tropes matching the given status."""
        return [t for t in self.active_tropes if t.status == status]

    def seed_discovery_from_origins(
        self, cartography: Any | None
    ) -> None:
        """Seed discovered regions from character origin hooks.

        For each character, find the ORIGIN narrative hook and map its text to
        a region whose ``origin`` field matches.  Discover that region and its
        adjacents.  If no match is found, fall back to the starting region.
        Also sets ``current_region`` to ``starting_region`` when characters exist.
        """
        if cartography is None or not self.characters:
            return

        from sidequest.game.character import HookType

        # Build origin→region_id lookup
        origin_to_region: dict[str, str] = {}
        for region_id, region in cartography.regions.items():
            if region.origin is not None:
                origin_to_region[region.origin] = region_id

        for char in self.characters:
            # Extract origin text from NarrativeHook(type=ORIGIN)
            origin_text: str | None = None
            for hook in char.hooks:
                if hook.type == HookType.ORIGIN:
                    origin_text = hook.text
                    break

            if origin_text is None:
                continue

            matched_region = origin_to_region.get(origin_text)
            if matched_region is None:
                # Fallback to starting region
                matched_region = cartography.starting_region

            # Discover the matched region
            if matched_region not in self.discovered_regions:
                self.discovered_regions.append(matched_region)

            # Discover adjacents
            region_def = cartography.regions.get(matched_region)
            if region_def is not None:
                for adj in region_def.adjacent:
                    if adj not in self.discovered_regions:
                        self.discovered_regions.append(adj)

        # Set current_region to starting_region
        self.current_region = cartography.starting_region

    def check_escalation_beats(
        self, trope_defs: list["TropeDefinition"],
    ) -> list[tuple[TropeState, "EscalationBeat"]]:
        """Check active tropes for newly crossed thresholds. Marks beats as fired."""
        from sidequest.genre.models import EscalationBeat, TropeDefinition

        defs_by_id = {td.id: td for td in trope_defs}
        fired: list[tuple[TropeState, EscalationBeat]] = []
        for ts in self.active_tropes:
            if ts.status in (TropeStatus.RESOLVED, TropeStatus.DORMANT):
                continue
            td = defs_by_id.get(ts.trope_definition_id)
            if td is None:
                continue
            for beat in td.escalation:
                if beat.at <= ts.progression and beat.at not in ts.fired_beats:
                    ts.fired_beats.append(beat.at)
                    fired.append((ts, beat))
        return fired

    def tick_passive_progression(
        self, trope_defs: list["TropeDefinition"],
    ) -> list[tuple[TropeState, "EscalationBeat"]]:
        """Advance all active tropes by passive rate. Returns newly fired beats."""
        from sidequest.genre.models import TropeDefinition

        defs_by_id = {td.id: td for td in trope_defs}
        for ts in self.active_tropes:
            if ts.status in (TropeStatus.RESOLVED, TropeStatus.DORMANT):
                continue
            td = defs_by_id.get(ts.trope_definition_id)
            if td is None or td.passive_progression is None:
                continue
            rate = td.passive_progression.rate_per_turn
            if rate > 0:
                ts.progression = min(1.0, ts.progression + rate)
        return self.check_escalation_beats(trope_defs)

    def advance_between_sessions(
        self, trope_defs: list["TropeDefinition"], elapsed_days: float,
    ) -> list[tuple[TropeState, "EscalationBeat"]]:
        """Advance tropes by elapsed real-time days since last session."""
        from sidequest.genre.models import TropeDefinition

        defs_by_id = {td.id: td for td in trope_defs}
        for ts in self.active_tropes:
            if ts.status in (TropeStatus.RESOLVED, TropeStatus.DORMANT):
                continue
            td = defs_by_id.get(ts.trope_definition_id)
            if td is None or td.passive_progression is None:
                continue
            rate = td.passive_progression.rate_per_day
            if rate > 0:
                ts.progression = min(1.0, ts.progression + rate * elapsed_days)
        return self.check_escalation_beats(trope_defs)

    def _enqueue_lore(self, content: str) -> None:
        """Enqueue a lore fragment to the worker if available."""
        if self.lore_worker is None:
            return
        try:
            from sidequest.lore.models import LoreFragment

            frag_id = f"lore_established:{hashlib.md5(content.encode()).hexdigest()[:8]}"
            frag = LoreFragment(
                id=frag_id,
                source="lore_established",
                content=content,
                token_estimate=max(1, len(content) // 4),
            )
            self.lore_worker.enqueue(frag)
        except Exception:
            _log.warning("Failed to enqueue lore fragment", exc_info=True)

    def _enqueue_npc_lore(self, npc: Any) -> None:
        """Index an NPC as a lore fragment so RAG can surface them when relevant."""
        if self.lore_worker is None:
            return
        try:
            from sidequest.lore.models import LoreFragment

            # Compact, disambiguated NPC description for embedding
            parts = [f"{npc.name} ({npc.role})"]
            if npc.location:
                parts.append(f"at {npc.location}")
            if npc.description:
                parts.append(f"— {npc.description}")
            if getattr(npc, "personality", ""):
                parts.append(f"Personality: {npc.personality}")
            if getattr(npc, "backstory", ""):
                parts.append(f"Background: {npc.backstory}")
            attitude = getattr(npc, "attitude", "neutral")
            if attitude != "neutral":
                parts.append(f"Attitude: {attitude}")
            content = " ".join(parts)

            frag_id = f"npc:{npc.id}"
            frag = LoreFragment(
                id=frag_id,
                source="npc",
                content=content,
                token_estimate=max(1, len(content) // 4),
                metadata={"npc_id": npc.id, "npc_name": npc.name},
            )
            self.lore_worker.enqueue(frag)
        except Exception:
            _log.warning("Failed to enqueue NPC lore for %s", getattr(npc, "name", "?"), exc_info=True)

    def _emit(self, msg: Any) -> None:
        """Send a message via the on_message callback if set."""
        if self.on_message is not None:
            self.on_message(msg)

    def to_json(self) -> str:
        return self.model_dump_json(indent=2)

    def save(self, path: Path, backup_dir: Path | None = None) -> None:
        """Save game state to a JSON file, optionally creating a backup.

        Uses atomic write (temp file + rename) to prevent corruption if
        the process crashes mid-write.
        """
        self.last_saved_at = datetime.now(tz=timezone.utc)
        tmp_path = path.with_suffix(".tmp")
        tmp_path.write_text(self.model_dump_json(indent=2))
        tmp_path.replace(path)
        if backup_dir is not None:
            self.create_backup(backup_dir)

    @classmethod
    def load(cls, path: Path) -> GameState:
        """Load game state from a JSON file."""
        return cls.model_validate_json(path.read_text())

    @staticmethod
    def _get_version_dirs(backups_root: Path) -> list[Path]:
        """Get all versioned backup directories sorted by version number."""
        if not backups_root.exists():
            return []
        return sorted(
            (d for d in backups_root.iterdir() if d.is_dir() and d.name.startswith("v")),
            key=lambda d: int(d.name[1:]),
        )

    def create_backup(self, backup_dir: Path) -> dict:
        """Create a versioned backup snapshot with metadata."""
        import json as _json

        backups_root = backup_dir / "backups"
        backups_root.mkdir(parents=True, exist_ok=True)

        existing = self._get_version_dirs(backups_root)
        version = (int(existing[-1].name[1:]) + 1) if existing else 1

        version_dir = backups_root / f"v{version}"
        version_dir.mkdir()

        # Write state
        (version_dir / "state.json").write_text(self.model_dump_json(indent=2))

        # Build metadata
        now = datetime.now(tz=timezone.utc)
        metadata = {
            "version": version,
            "timestamp": now.isoformat(),
            "genre_slug": self.genre_slug,
            "world_slug": self.world_slug,
            "character_count": len(self.characters),
            "location": self.location,
            "time_of_day": self.time_of_day,
        }

        (version_dir / "metadata.json").write_text(
            _json.dumps(metadata, indent=2)
        )

        return metadata

    @classmethod
    def restore_from_backup(
        cls, backup_dir: Path, version: int | None = None
    ) -> GameState:
        """Restore game state from a versioned backup."""
        backups_root = backup_dir / "backups"

        if version is None:
            existing = cls._get_version_dirs(backups_root)
            if not existing:
                raise FileNotFoundError("No backups found")
            version_dir = existing[-1]
        else:
            version_dir = backups_root / f"v{version}"

        state_file = version_dir / "state.json"
        if not state_file.exists():
            resolved_version = version if version is not None else version_dir.name
            raise FileNotFoundError(f"Backup version {resolved_version} not found at {state_file}")

        return cls.model_validate_json(state_file.read_text())

    @classmethod
    def list_backups(cls, backup_dir: Path) -> list[dict]:
        """List all available backups with their metadata."""
        import json as _json

        backups_root = backup_dir / "backups"
        result = []
        for d in cls._get_version_dirs(backups_root):
            meta_file = d / "metadata.json"
            if meta_file.exists():
                result.append(_json.loads(meta_file.read_text()))
        return result

    def apply_combat_patch(self, patch: Any) -> None:
        """Apply a CombatPatch to the combat state, syncing character HP."""
        from sidequest.agents.combat import CombatPatch

        if not isinstance(patch, CombatPatch):
            raise TypeError("Expected a CombatPatch instance")

        updates = patch.model_dump(exclude_none=True)

        # Extract hp_changes before applying to combat state
        hp_changes: dict[str, int] = updates.pop("hp_changes", {})

        # Merge into current combat state
        if updates:
            current = self.combat.model_dump()
            current.update(updates)
            self.combat = CombatState(**current)

        # Sync character HP with clamping
        for char in self.characters:
            if char.name in hp_changes:
                char.hp = max(0, min(char.max_hp, char.hp + hp_changes[char.name]))

        # Emit state change events
        self._emit("combat_state_changed")
        if hp_changes:
            self._emit("character_stats_changed")

    def apply_chase_patch(self, patch: Any) -> None:
        """Apply a ChasePatch to the chase state, handling rig damage and beats."""
        from sidequest.game.chase import ChasePatch, RigStats

        if not isinstance(patch, ChasePatch):
            raise TypeError("Expected a ChasePatch instance")

        updates = patch.model_dump(exclude_none=True)

        # Extract special fields before merging
        rig_damage: int = updates.pop("rig_damage", 0)
        beat_data = updates.pop("beat", None)

        # Merge into current chase state
        if updates:
            current = self.chase.model_dump()
            current.update(updates)
            self.chase = ChaseState(**current)

        # Append beat if provided
        if beat_data is not None:
            from sidequest.game.chase import ChaseBeat
            if isinstance(beat_data, dict):
                beat_data = ChaseBeat(**beat_data)
            self.chase.beats.append(beat_data)

        # Apply rig damage with clamping
        if rig_damage and self.chase.rig is not None:
            new_hp = max(0, self.chase.rig.rig_hp - rig_damage)
            self.chase.rig = RigStats(
                rig_hp=new_hp,
                max_rig_hp=self.chase.rig.max_rig_hp,
                speed=self.chase.rig.speed,
                armor=self.chase.rig.armor,
                maneuver=self.chase.rig.maneuver,
                fuel=self.chase.rig.fuel,
                max_fuel=self.chase.rig.max_fuel,
                rig_type=self.chase.rig.rig_type,
            )

        # Emit state change events
        self._emit("chase_state_changed")

    def apply_patch(self, patch: dict, genre_pack: object | None = None) -> None:
        """Apply a partial update from the world_state agent."""
        _known_keys = {
            "location", "time_of_day", "current_region", "discover_regions",
            "discover_routes", "discover_landmarks", "notes", "hp_changes",
            "narrative_log_entry", "combat", "atmosphere", "active_stakes",
            "active_quests", "quest_updates", "tone_axes", "npcs_present",
            "npc_attitudes", "gold_delta", "items_gained", "items_lost",
            "xp_gained", "character_progression", "lore_established",
            "inventory_events", "character_knowledge",
        }
        _applied = [k for k in patch if k in _known_keys]
        _ignored = [k for k in patch if k not in _known_keys]
        if _ignored:
            _log.warning("STATE_PATCH: ignoring unknown keys: %s (applied: %s)", _ignored, _applied)
        _log.info("STATE_PATCH: applying %d keys: %s", len(_applied), _applied)
        if "location" in patch:
            self.location = patch["location"]

        if "time_of_day" in patch:
            self.time_of_day = patch["time_of_day"]

        # Cartography discovery patches
        if "current_region" in patch:
            region = patch["current_region"]
            self.current_region = region
            if region and region not in self.discovered_regions:
                self.discovered_regions.append(region)

        if "discover_regions" in patch:
            for entry in patch["discover_regions"]:
                if entry not in self.discovered_regions:
                    self.discovered_regions.append(entry)

        if "discover_routes" in patch:
            for entry in patch["discover_routes"]:
                if entry not in self.discovered_routes:
                    self.discovered_routes.append(entry)

        if "quest_updates" in patch:
            self.quest_log.update(patch["quest_updates"])

        if "notes" in patch and isinstance(patch["notes"], str):
            self.notes.append(patch["notes"])

        # Per-character HP changes
        hp_changes: dict[str, int] = patch.get("hp_changes", {})
        for char in self.characters:
            if char.name in hp_changes:
                char.hp = max(0, min(char.max_hp, char.hp + hp_changes[char.name]))

        # Narrative log entry
        if "narrative_log_entry" in patch and isinstance(
            patch["narrative_log_entry"], dict
        ):
            self.narrative_log.append(NarrativeEntry.model_validate(patch["narrative_log_entry"]))

        # Combat state updates (partial merge)
        if "combat" in patch:
            combat_data = patch["combat"]
            if isinstance(combat_data, dict):
                current = self.combat.model_dump()
                current.update(combat_data)
                self.combat = CombatState(**current)

        # Scene context fields
        if "atmosphere" in patch:
            self.atmosphere = patch["atmosphere"]

        if "active_stakes" in patch:
            self.active_stakes = patch["active_stakes"]

        if "points_of_interest" in patch:
            self.points_of_interest = patch["points_of_interest"]

        if "lore_established" in patch:
            for entry in patch["lore_established"]:
                if entry not in self.lore_established:
                    self.lore_established.append(entry)
                    self._enqueue_lore(entry)

        # Character knowledge accumulation
        if "character_knowledge" in patch:
            from sidequest.game.character import KnownFact

            char_by_name = {c.name: c for c in self.characters}
            for entry in patch["character_knowledge"]:
                char = char_by_name.get(entry.get("character"))
                if char is None:
                    continue
                fact_text = entry.get("fact", "")
                if any(kf.fact == fact_text for kf in char.known_facts):
                    continue
                char.known_facts.append(KnownFact(
                    fact=fact_text,
                    source=entry.get("source", ""),
                    category=entry.get("category", "observation"),
                ))

        # Genie wish patches — add or update wishes
        if "genie_wish" in patch:
            from sidequest.game.consequence import GenieWish, WishStatus

            wish_data = patch["genie_wish"]
            if isinstance(wish_data, dict):
                # Update existing wish by id, or create new one
                wish_id = wish_data.get("id")
                existing = next((w for w in self.genie_wishes if w.id == wish_id), None) if wish_id else None
                if existing is not None:
                    if "status" in wish_data:
                        existing.status = WishStatus(wish_data["status"])
                    if "consequence_description" in wish_data:
                        existing.consequence_description = wish_data["consequence_description"]
                else:
                    try:
                        self.genie_wishes.append(GenieWish(**wish_data))
                    except Exception:
                        _log.warning("Invalid genie_wish patch: %s", wish_data)

        # Axis values merge by axis_id
        if "axis_values" in patch:
            incoming = {
                av["axis_id"]: av["value"] for av in patch["axis_values"]
            }
            for existing in self.axis_values:
                if existing.axis_id in incoming:
                    existing.value = incoming[existing.axis_id]

        # Upsert NPCs from npcs_present into the registry
        if "npcs_present" in patch:
            from sidequest.game.npc import NPC

            for npc_data in patch["npcs_present"]:
                raw_name = npc_data.get("name", "")
                npc_id = npc_data.get("id") or (
                    raw_name.lower().replace(" ", "_") if raw_name else ""
                )
                if not npc_id:
                    _log.warning("NPC_UPSERT: skipping NPC with empty id/name: %s", npc_data)
                    continue
                existing = None
                for npc in self.npc_registry.npcs:
                    if npc.id == npc_id or npc.name.lower() == raw_name.lower():
                        existing = npc
                        break
                if existing:
                    _log.info("NPC_UPSERT: updating existing '%s' (fields: %s)",
                              existing.name, [k for k in npc_data if k not in ("id", "name")])
                    # Update mutable fields — don't silently drop personality,
                    # backstory, relationships, etc. on re-encounter
                    _npc_str_fields = ("description", "location", "personality",
                                       "backstory", "role")
                    for field in _npc_str_fields:
                        if field in npc_data:
                            setattr(existing, field, npc_data[field])
                    # Locked identity fields — set once, never overwrite
                    if not existing.pronouns and npc_data.get("pronouns"):
                        existing.pronouns = npc_data["pronouns"]
                    if not existing.appearance and npc_data.get("appearance"):
                        existing.appearance = npc_data["appearance"]
                    if "disposition" in npc_data and isinstance(npc_data["disposition"], int):
                        existing.disposition = npc_data["disposition"]
                    if "dialogue_quirks" in npc_data and isinstance(npc_data["dialogue_quirks"], list):
                        existing.dialogue_quirks = npc_data["dialogue_quirks"]
                    self._enqueue_npc_lore(existing)
                else:
                    try:
                        raw_disp = npc_data.get("disposition", 0)
                        disposition = raw_disp if isinstance(raw_disp, int) else 0
                        npc = NPC(
                            id=npc_id,
                            name=npc_data.get("name", npc_id),
                            role=npc_data.get("role", "unknown"),
                            description=npc_data.get("description", ""),
                            pronouns=npc_data.get("pronouns", ""),
                            appearance=npc_data.get("appearance", ""),
                            disposition=disposition,
                            location=npc_data.get("location", ""),
                        )
                        self.npc_registry.add(npc)
                        self._enqueue_npc_lore(npc)
                    except Exception:
                        _log.exception(
                            "Skipping malformed NPC data: %s", npc_data,
                        )

        # Wire npc_attitudes to update NPC dispositions (with coercion)
        if "npc_attitudes" in patch:
            from sidequest.game.npc import derive_attitude

            for npc_name, attitude_str in patch["npc_attitudes"].items():
                for npc in self.npc_registry.npcs:
                    if npc.name.lower() == npc_name.lower():
                        disposition = _coerce_attitude(attitude_str)
                        if disposition is not None:
                            npc.disposition = disposition
                            npc.attitude = derive_attitude(npc.disposition)
                        # None means skip (e.g. "deceased")
                        break

        # Inventory changes applied to the first character (simplification)
        if self.characters:
            inv = self.characters[0].inventory
            for item in patch.get("inventory_add", []):
                inv.unstructured.append(item)
            for item in patch.get("inventory_remove", []):
                if item in inv.unstructured:
                    inv.unstructured.remove(item)
                else:
                    inv.remove_item(item)

        # Character evolution updates (relationships, emotional state, goals)
        if "character_updates" in patch:
            char_by_name = {c.name: c for c in self.characters}
            for char_name, updates in patch["character_updates"].items():
                char = char_by_name.get(char_name)
                if char is None:
                    continue

                # Relationship operations
                for rel_data in updates.get("relationships_add", []):
                    char.relationships.append(
                        Relationship(
                            target=rel_data["target"],
                            description=rel_data["description"],
                        )
                    )
                for rel_data in updates.get("relationships_update", []):
                    for rel in char.relationships:
                        if rel.target == rel_data["target"]:
                            rel.description = rel_data["description"]
                            break
                for target_name in updates.get("relationships_remove", []):
                    char.relationships = [
                        r for r in char.relationships if r.target != target_name
                    ]

                # Emotional state and situation
                if "emotional_state" in updates:
                    char.narrative_state.emotional_state = updates["emotional_state"]
                if "situation" in updates:
                    char.narrative_state.situation = updates["situation"]

                # Goal operations
                if "goals_replace" in updates:
                    char.narrative_state.goals = list(updates["goals_replace"])
                else:
                    for goal in updates.get("goals_add", []):
                        if goal not in char.narrative_state.goals:
                            char.narrative_state.goals.append(goal)
                    for goal in updates.get("goals_remove", []):
                        if goal in char.narrative_state.goals:
                            char.narrative_state.goals.remove(goal)

                # Per-character inventory operations
                for item in updates.get("inventory_add", []):
                    char.inventory.unstructured.append(item)
                for item in updates.get("inventory_remove", []):
                    if item in char.inventory.unstructured:
                        char.inventory.unstructured.remove(item)
                    else:
                        char.inventory.remove_item(item)

                # Ad-hoc item promotion (coal-to-diamond)
                for promo in updates.get("inventory_promote", []):
                    from sidequest.game.promotion import promote_item

                    promo_kwargs = dict(promo)
                    promo_name = promo_kwargs.pop("name", None)
                    if promo_name is not None:
                        promote_item(char.inventory, promo_name, **promo_kwargs)

                # Status operations
                for status in updates.get("statuses_add", []):
                    if status not in char.statuses:
                        char.statuses.append(status)
                for status in updates.get("statuses_remove", []):
                    if status in char.statuses:
                        char.statuses.remove(status)

        # Progression patches (affinities, milestones, level-up)
        if "progression" in patch:
            prog_data = patch["progression"]
            if isinstance(prog_data, dict):
                # Determine target character
                char_name = prog_data.get("character")
                if char_name is not None:
                    prog_char = next((c for c in self.characters if c.name == char_name), None)
                else:
                    prog_char = self.characters[0] if self.characters else None

                if prog_char is not None and prog_char.progression is not None:
                    # Affinity progress updates
                    if "affinities" in prog_data and isinstance(prog_data["affinities"], dict):
                        affinity_by_name = {a.name: a for a in prog_char.progression.affinities}
                        for aff_name, aff_updates in prog_data["affinities"].items():
                            affinity = affinity_by_name.get(aff_name)
                            if affinity is None or not isinstance(aff_updates, dict):
                                continue
                            progress_val = aff_updates.get("progress")
                            try:
                                if isinstance(progress_val, str) and progress_val.startswith("+"):
                                    affinity.progress = max(0, affinity.progress + int(progress_val[1:]))
                                elif progress_val is not None:
                                    affinity.progress = max(0, int(progress_val))
                            except (ValueError, TypeError):
                                pass  # Skip malformed values

                    # Milestone appends (dedup)
                    if "milestones_add" in prog_data:
                        milestones_add = prog_data["milestones_add"]
                        if isinstance(milestones_add, list):
                            for milestone in milestones_add:
                                if milestone not in prog_char.progression.milestones:
                                    prog_char.progression.milestones.append(milestone)
                                    prog_char.progression.milestone_count += 1

                    # Level-up (only on exact True)
                    if prog_data.get("level_up") is True:
                        class_hp_bases: dict[str, int] = {}
                        default_hp = 8
                        if genre_pack is not None:
                            class_hp_bases = genre_pack.rules.class_hp_bases  # type: ignore[attr-defined]
                            default_hp = genre_pack.rules.default_hp or 8  # type: ignore[attr-defined]
                        base = class_hp_bases.get(prog_char.char_class, default_hp)
                        prog_char.level += 1
                        prog_char.max_hp = base * prog_char.level
                        prog_char.hp = prog_char.max_hp
                        prog_char.progression.milestone_count = 0
                        self._emit("character_stats_changed")

        # Item evolution patches
        if "item_evolve" in patch and self.characters:
            from sidequest.game.progression import evolve_item

            inv = self.characters[0].inventory
            item_evolve_changed = False

            for entry in patch["item_evolve"]:
                item_name = entry.get("name")
                item = inv.find_by_name(item_name) if item_name else None
                if item is None:
                    continue

                narrative_weight_delta = entry.get("narrative_weight_delta")
                if narrative_weight_delta is not None:
                    item.narrative_weight = min(1.0, item.narrative_weight + narrative_weight_delta)
                    continue

                power_level_delta = entry.get("power_level_delta", 0)
                lore_entry = entry.get("lore_entry", "")
                new_name = entry.get("new_name")

                evolve_item(item, power_level_delta=power_level_delta, lore_entry=lore_entry, new_name=new_name)

                # Tag the item based on what was applied
                if new_name is not None and "named" not in item.tags:
                    item.tags = list(item.tags) + ["named"]
                if power_level_delta and "power_up" not in item.tags:
                    item.tags = list(item.tags) + ["power_up"]

                # Sync lore to lore_established
                if lore_entry:
                    if lore_entry not in self.lore_established:
                        self.lore_established.append(lore_entry)
                        self._enqueue_lore(lore_entry)

                item_evolve_changed = True

            if item_evolve_changed:
                self._emit("character_stats_changed")

        # Emit state change events
        if "hp_changes" in patch and patch["hp_changes"]:
            self._emit("character_stats_changed")
        if "quest_updates" in patch and patch["quest_updates"]:
            self._emit("quest_log_changed")
        if "combat" in patch:
            self._emit("combat_state_changed")
