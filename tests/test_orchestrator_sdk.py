"""Tests for E1-7: Claude team mode orchestration via CLI agents.

Replaces pexpect-based ClaudeSession with a two-mode agent architecture:
- **Headless mode**: `claude -p` subprocesses for production use
- **Tmux mode**: Visible tmux panes for debugging and evaluation

Uses Claude Max subscription via the `claude` CLI — no API key needed.

Acceptance criteria:
  AC1: ClaudeAgent replaces ClaudeSession with two execution modes
  AC2: Headless mode uses `claude -p` with session persistence
  AC3: Tmux mode spawns agents in visible tmux panes
  AC4: Orchestrator manages agent lifecycle in both modes
  AC5: Message passing between Python orchestrator and CLI agents
  AC6: Conversation history persists across turns via --session-id
  AC7: Graceful error handling (timeouts, agent failures)
  AC8: No pexpect dependency in the new orchestrator
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import uuid
from unittest.mock import patch

import pytest

from sidequest.game.state import GameState
from sidequest.agents.narrator import NARRATOR_SYSTEM_PROMPT
from sidequest.agents.combat import COMBAT_SYSTEM_PROMPT
from sidequest.agents.npc import NPC_SYSTEM_PROMPT
from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT


# ---------------------------------------------------------------------------
# AC1: ClaudeAgent class with two execution modes
# ---------------------------------------------------------------------------


class TestClaudeAgentImport:
    """AC1: ClaudeAgent is importable and replaces ClaudeSession."""

    def test_import_claude_agent(self):
        from sidequest.orchestrator import ClaudeAgent

        assert ClaudeAgent is not None

    def test_import_execution_mode_enum(self):
        """Execution mode should be an enum or literal type."""
        from sidequest.orchestrator import ExecutionMode

        assert hasattr(ExecutionMode, "HEADLESS")
        assert hasattr(ExecutionMode, "TMUX")


class TestClaudeAgentInit:
    """AC1: ClaudeAgent stores configuration for CLI-based agent sessions."""

    def test_init_stores_name(self):
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        assert agent.name == "narrator"

    def test_init_stores_system_prompt(self):
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        assert agent.system_prompt == NARRATOR_SYSTEM_PROMPT

    def test_init_stores_mode(self):
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        assert agent.mode == ExecutionMode.HEADLESS

    def test_init_tmux_mode(self):
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.TMUX)
        assert agent.mode == ExecutionMode.TMUX

    def test_init_default_mode_is_headless(self):
        """Default mode should be headless (production)."""
        from sidequest.orchestrator import ClaudeAgent

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT)
        from sidequest.orchestrator import ExecutionMode

        assert agent.mode == ExecutionMode.HEADLESS

    def test_init_accepts_model(self):
        from sidequest.orchestrator import ClaudeAgent

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT, model="sonnet")
        assert agent.model == "sonnet"

    def test_init_default_model(self):
        """Should default to a sensible model."""
        from sidequest.orchestrator import ClaudeAgent

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT)
        assert agent.model is not None

    def test_init_assigns_session_id(self):
        """Each agent gets a UUID session ID for conversation persistence."""
        from sidequest.orchestrator import ClaudeAgent

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT)
        assert agent.session_id is not None
        # Should be a valid UUID
        uuid.UUID(agent.session_id)

    def test_init_unique_session_ids(self):
        """Two agents get different session IDs."""
        from sidequest.orchestrator import ClaudeAgent

        a1 = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT)
        a2 = ClaudeAgent("combat", COMBAT_SYSTEM_PROMPT)
        assert a1.session_id != a2.session_id


# ---------------------------------------------------------------------------
# AC2: Headless mode — `claude -p` subprocesses
# ---------------------------------------------------------------------------


class TestHeadlessMode:
    """AC2: Headless mode sends messages via `claude -p` subprocess calls."""

    @patch("subprocess.run")
    def test_send_invokes_claude_cli(self, mock_run):
        """send() spawns a `claude -p` subprocess."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "The tavern is dimly lit."}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("I look around the tavern")

        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        assert cmd[0] == "claude"
        assert "-p" in cmd

    @patch("subprocess.run")
    def test_send_passes_system_prompt(self, mock_run):
        """send() includes --system-prompt in the CLI args."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("test")

        cmd = mock_run.call_args[0][0]
        assert "--system-prompt" in cmd

    @patch("subprocess.run")
    def test_send_passes_session_id(self, mock_run):
        """send() includes --session-id for conversation persistence."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("test")

        cmd = mock_run.call_args[0][0]
        assert "--session-id" in cmd
        # The session UUID should be in the command
        sid_idx = cmd.index("--session-id") + 1
        uuid.UUID(cmd[sid_idx])  # Should be a valid UUID

    @patch("subprocess.run")
    def test_send_uses_json_output_format(self, mock_run):
        """send() requests JSON output for structured parsing."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("test")

        cmd = mock_run.call_args[0][0]
        assert "--output-format" in cmd
        fmt_idx = cmd.index("--output-format") + 1
        assert cmd[fmt_idx] == "json"

    @patch("subprocess.run")
    def test_send_passes_model_flag(self, mock_run):
        """send() includes --model if a model is configured."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator",
            NARRATOR_SYSTEM_PROMPT,
            mode=ExecutionMode.HEADLESS,
            model="sonnet",
        )
        agent.send("test")

        cmd = mock_run.call_args[0][0]
        assert "--model" in cmd
        model_idx = cmd.index("--model") + 1
        assert cmd[model_idx] == "sonnet"

    @patch("subprocess.run")
    def test_send_returns_text_response(self, mock_run):
        """send() extracts and returns the text response from JSON output."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "The tavern door creaks open."}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        result = agent.send("I open the tavern door")
        assert "tavern door creaks open" in result

    @patch("subprocess.run")
    def test_send_passes_message_as_prompt_arg(self, mock_run):
        """The player message is passed as the prompt argument to claude."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("I look around the room")

        cmd = mock_run.call_args[0][0]
        # The message should appear in the command (as the prompt argument)
        assert "I look around the room" in " ".join(cmd)

    @patch("subprocess.run")
    def test_send_uses_permission_bypass(self, mock_run):
        """Headless agents should skip permission prompts."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("test")

        cmd = mock_run.call_args[0][0]
        # Should have some permission mode that avoids interactive prompts
        cmd_str = " ".join(cmd)
        assert "--permission-mode" in cmd_str or "--allowedTools" in cmd_str


# ---------------------------------------------------------------------------
# AC6: Conversation persistence via --session-id
# ---------------------------------------------------------------------------


class TestSessionPersistence:
    """AC6: Conversation history persists across turns."""

    @patch("subprocess.run")
    def test_same_session_id_across_sends(self, mock_run):
        """First send uses --session-id, subsequent sends use --resume with same ID."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("first message")
        agent.send("second message")

        calls = mock_run.call_args_list
        assert len(calls) == 2

        # First call uses --session-id
        cmd1 = calls[0][0][0]
        assert "--session-id" in cmd1
        sid1 = cmd1[cmd1.index("--session-id") + 1]

        # Second call uses --resume with the same session ID
        cmd2 = calls[1][0][0]
        assert "--resume" in cmd2
        assert "--session-id" not in cmd2
        sid2 = cmd2[cmd2.index("--resume") + 1]

        assert sid1 == sid2

    @patch("subprocess.run")
    def test_resume_flag_on_subsequent_calls(self, mock_run):
        """After first send, subsequent calls should use --resume to continue."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("first message")
        agent.send("second message")

        # Second call should include --resume with the session id
        second_cmd = mock_run.call_args_list[1][0][0]
        cmd_str = " ".join(second_cmd)
        assert "--resume" in cmd_str or "--session-id" in cmd_str


# ---------------------------------------------------------------------------
# AC3: Tmux mode — visible panes for debugging
# ---------------------------------------------------------------------------


class TestTmuxMode:
    """AC3: Tmux mode spawns agents in visible tmux panes."""

    @patch("subprocess.run")
    def test_start_creates_tmux_session(self, mock_run):
        """start() in tmux mode creates a tmux session for the agent."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="",
            stderr="",
        )

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.TMUX)
        agent.start()

        # Should have called tmux to create a session/pane
        calls = [" ".join(c[0][0]) for c in mock_run.call_args_list]
        assert any("tmux" in c for c in calls)

    @patch("subprocess.run")
    def test_tmux_session_named_after_agent(self, mock_run):
        """Tmux session/pane is named after the agent for easy identification."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="",
            stderr="",
        )

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.TMUX)
        agent.start()

        calls = [" ".join(c[0][0]) for c in mock_run.call_args_list]
        # The agent name should appear in the tmux command
        assert any("narrator" in c and "tmux" in c for c in calls)

    @patch("subprocess.run")
    def test_stop_kills_tmux_pane(self, mock_run):
        """stop() in tmux mode tears down the tmux pane."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="",
            stderr="",
        )

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.TMUX)
        agent.start()
        mock_run.reset_mock()

        agent.stop()

        calls = [" ".join(c[0][0]) for c in mock_run.call_args_list]
        # Should call tmux kill-pane or kill-session
        assert any("tmux" in c and ("kill" in c or "send-keys" in c) for c in calls)

    @patch("subprocess.run")
    def test_tmux_send_uses_send_keys(self, mock_run):
        """send() in tmux mode uses tmux send-keys to relay messages."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        # start call
        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="",
            stderr="",
        )

        agent = ClaudeAgent("narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.TMUX)
        agent.start()
        mock_run.reset_mock()

        # For tmux mode, send needs a way to get the response back
        # The exact mechanism may vary (capture-pane, file-based, etc.)
        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="The tavern is quiet.",
            stderr="",
        )

        agent.send("I look around")

        calls = [" ".join(c[0][0]) for c in mock_run.call_args_list]
        assert any("tmux" in c and "send-keys" in c for c in calls)


# ---------------------------------------------------------------------------
# AC4: Orchestrator manages agent lifecycle
# ---------------------------------------------------------------------------


class TestOrchestratorLifecycle:
    """AC4: Orchestrator creates and manages ClaudeAgent instances."""

    def test_orchestrator_creates_claude_agents(self):
        """Orchestrator creates ClaudeAgent instances, not ClaudeSession."""
        from sidequest.orchestrator import ClaudeAgent, Orchestrator

        state = GameState()
        orch = Orchestrator(state)

        for session in orch.sessions.values():
            assert isinstance(session, ClaudeAgent)

    def test_orchestrator_has_four_agents(self):
        """Orchestrator creates sessions for narrator, combat, npc, world_state."""
        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orch = Orchestrator(state)

        assert set(orch.sessions.keys()) == {"narrator", "combat", "npc", "world_state"}

    def test_orchestrator_assigns_correct_prompts(self):
        """Each agent gets the right system prompt."""
        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orch = Orchestrator(state)

        assert orch.sessions["narrator"].system_prompt.startswith(
            NARRATOR_SYSTEM_PROMPT
        )
        assert orch.sessions["combat"].system_prompt.startswith(COMBAT_SYSTEM_PROMPT)
        assert orch.sessions["npc"].system_prompt.startswith(NPC_SYSTEM_PROMPT)
        assert orch.sessions["world_state"].system_prompt.startswith(
            WORLD_STATE_SYSTEM_PROMPT
        )

    def test_orchestrator_accepts_mode(self):
        """Orchestrator accepts an execution mode for all agents."""
        from sidequest.orchestrator import ExecutionMode, Orchestrator

        state = GameState()
        orch = Orchestrator(state, mode=ExecutionMode.TMUX)

        for session in orch.sessions.values():
            assert session.mode == ExecutionMode.TMUX

    def test_orchestrator_default_headless(self):
        """Orchestrator defaults to headless mode."""
        from sidequest.orchestrator import ExecutionMode, Orchestrator

        state = GameState()
        orch = Orchestrator(state)

        for session in orch.sessions.values():
            assert session.mode == ExecutionMode.HEADLESS

    @pytest.mark.asyncio
    @patch("subprocess.run")
    async def test_start_starts_all_agents(self, mock_run):
        """start() initializes all agent sessions."""
        from sidequest.orchestrator import ExecutionMode, Orchestrator

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="",
            stderr="",
        )

        state = GameState()
        orch = Orchestrator(state, mode=ExecutionMode.TMUX)
        await orch.start()

        # Should have created tmux sessions for all 4 agents
        calls = [" ".join(c[0][0]) for c in mock_run.call_args_list]
        tmux_calls = [c for c in calls if "tmux" in c]
        assert len(tmux_calls) >= 4

    def test_start_is_awaitable(self):
        """start() must be async so main.py can await it (F1 fix)."""
        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orch = Orchestrator(state)
        import inspect

        assert inspect.iscoroutinefunction(orch.start)

    @pytest.mark.asyncio
    async def test_stop_does_not_raise(self):
        """stop() completes without error (no-op for stateless subprocesses)."""
        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orch = Orchestrator(state)
        # stop() is a no-op for headless mode — should not raise
        await orch.stop()


# ---------------------------------------------------------------------------
# AC5: Message passing — orchestrator to agents
# ---------------------------------------------------------------------------


class TestMessagePassing:
    """AC5: Orchestrator routes player input to CLI agents and gets responses."""

    @patch("subprocess.run")
    def test_handle_player_input_routes_to_narrator(self, mock_run):
        """Exploration input routes to narrator and returns its response."""
        from sidequest.orchestrator import Orchestrator

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "You see a dark forest."}),
            stderr="",
        )

        state = GameState()
        orch = Orchestrator(state)
        result = asyncio.run(orch.handle_player_input("I look around"))

        assert "dark forest" in result

    @patch("subprocess.run")
    def test_handle_player_input_routes_to_combat(self, mock_run):
        """Combat input routes to combat agent."""
        from sidequest.orchestrator import Orchestrator

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "You swing your sword!"}),
            stderr="",
        )

        state = GameState()
        orch = Orchestrator(state)
        result = asyncio.run(orch.handle_player_input("I attack the goblin"))

        assert "swing" in result.lower() or "sword" in result.lower()

    @patch("subprocess.run")
    def test_handle_player_input_includes_game_state_context(self, mock_run):
        """Player messages include game state context."""
        from sidequest.orchestrator import Orchestrator

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        state = GameState(location="The Rusty Tankard")
        orch = Orchestrator(state)
        asyncio.run(orch.handle_player_input("I look around"))

        # The first call (to narrator) should include the game state
        first_cmd = mock_run.call_args_list[0][0][0]
        prompt_text = " ".join(first_cmd)
        assert "GAME STATE" in prompt_text or "Rusty Tankard" in prompt_text

    @patch("subprocess.run")
    def test_world_state_called_after_agent_response(self, mock_run):
        """After the primary agent responds, world_state is called for updates."""
        from sidequest.orchestrator import Orchestrator

        narrator_response = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "You enter the forest."}),
            stderr="",
        )
        state_response = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": '{"location": "Dark forest"}'}),
            stderr="",
        )
        mock_run.side_effect = [narrator_response, state_response]

        state = GameState()
        orch = Orchestrator(state)
        asyncio.run(orch.handle_player_input("I walk into the forest"))

        # Should have made 2 subprocess calls: narrator + world_state
        assert mock_run.call_count == 2

    @patch("subprocess.run")
    def test_state_patch_applied(self, mock_run):
        """World state agent's JSON patch is applied to game state."""
        from sidequest.orchestrator import Orchestrator

        narrator_response = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "You enter the forest."}),
            stderr="",
        )
        state_response = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": '{"location": "Dark forest"}'}),
            stderr="",
        )
        mock_run.side_effect = [narrator_response, state_response]

        state = GameState()
        orch = Orchestrator(state)
        asyncio.run(orch.handle_player_input("I walk into the forest"))

        assert state.location == "Dark forest"


# ---------------------------------------------------------------------------
# AC7: Error handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """AC7: Graceful handling of agent failures and timeouts."""

    @patch("subprocess.run")
    def test_subprocess_timeout_raises(self, mock_run):
        """Agent timeout should raise a descriptive exception."""
        from sidequest.orchestrator import AgentTimeoutError, ClaudeAgent, ExecutionMode

        mock_run.side_effect = subprocess.TimeoutExpired(cmd="claude", timeout=120)

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )

        with pytest.raises(AgentTimeoutError):
            agent.send("test")

    @patch("subprocess.run")
    def test_subprocess_failure_raises(self, mock_run):
        """Non-zero exit code should raise a descriptive exception."""
        from sidequest.orchestrator import AgentError, ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=1,
            stdout="",
            stderr="Error: something went wrong",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )

        with pytest.raises(AgentError):
            agent.send("test")

    @patch("subprocess.run")
    def test_invalid_json_output_handled(self, mock_run):
        """If claude returns non-JSON output, handle gracefully."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="This is plain text, not JSON",
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        # Should still return something useful, not crash
        result = agent.send("test")
        assert isinstance(result, str)
        assert len(result) > 0

    @patch("subprocess.run")
    def test_world_state_invalid_json_doesnt_crash(self, mock_run):
        """If world_state returns garbage, orchestrator doesn't crash."""
        from sidequest.orchestrator import Orchestrator

        narrator_response = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "Narration."}),
            stderr="",
        )
        state_response = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "not valid json at all"}),
            stderr="",
        )
        mock_run.side_effect = [narrator_response, state_response]

        state = GameState()
        original_location = state.location
        orch = Orchestrator(state)
        result = asyncio.run(orch.handle_player_input("I look around"))

        assert "Narration" in result
        assert state.location == original_location

    @patch("subprocess.run")
    def test_send_has_timeout(self, mock_run):
        """send() passes a timeout to subprocess.run."""
        from sidequest.orchestrator import ClaudeAgent, ExecutionMode

        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"result": "response"}),
            stderr="",
        )

        agent = ClaudeAgent(
            "narrator", NARRATOR_SYSTEM_PROMPT, mode=ExecutionMode.HEADLESS
        )
        agent.send("test")

        call_kwargs = mock_run.call_args[1]
        assert "timeout" in call_kwargs
        assert call_kwargs["timeout"] > 0


# ---------------------------------------------------------------------------
# AC8: No pexpect dependency
# ---------------------------------------------------------------------------


class TestNoPexpectDependency:
    """AC8: The orchestrator module should not import pexpect."""

    def test_no_pexpect_in_source(self):
        """orchestrator.py source should not reference pexpect."""
        import importlib.util

        spec = importlib.util.find_spec("sidequest.orchestrator")
        assert spec is not None and spec.origin is not None

        with open(spec.origin) as f:
            content = f.read()

        assert "pexpect" not in content, (
            "orchestrator.py should not depend on pexpect — "
            "use subprocess and tmux instead"
        )


# ---------------------------------------------------------------------------
# Routing integration (unchanged behaviour with new backend)
# ---------------------------------------------------------------------------


class TestRoutingPreserved:
    """Routing uses IntentRouter; falls back to narrator without LLM."""

    def test_route_returns_intent_route(self):
        from sidequest.orchestrator import Orchestrator
        from sidequest.agents.intent_router import IntentRoute

        state = GameState()
        orch = Orchestrator(state)
        result = orch._route("I attack the goblin")
        assert isinstance(result, IntentRoute)
        assert result.primary_agent == "combat"

    def test_route_fallback_on_unconfigured_llm(self):
        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orch = Orchestrator(state)
        result = orch._route("I talk to the innkeeper")
        assert result.primary_agent == "narrator"

    def test_route_fallback_exploration(self):
        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orch = Orchestrator(state)
        result = orch._route("I search the chest")
        assert result.primary_agent == "narrator"


# ---------------------------------------------------------------------------
# Custom exception types
# ---------------------------------------------------------------------------


class TestExceptionTypes:
    """Custom exceptions for agent errors."""

    def test_agent_error_importable(self):
        from sidequest.orchestrator import AgentError

        assert issubclass(AgentError, Exception)

    def test_agent_timeout_error_importable(self):
        from sidequest.orchestrator import AgentTimeoutError

        assert issubclass(AgentTimeoutError, Exception)

    def test_timeout_is_subclass_of_agent_error(self):
        """AgentTimeoutError should be a subclass of AgentError."""
        from sidequest.orchestrator import AgentError, AgentTimeoutError

        assert issubclass(AgentTimeoutError, AgentError)
