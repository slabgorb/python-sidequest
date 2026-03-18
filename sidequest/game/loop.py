"""Async game loop that coordinates text and image display."""

from __future__ import annotations

import asyncio

from rich.console import Console
from rich.prompt import Prompt

from sidequest.renderer.base import Renderer
from sidequest.renderer.display import ImageDisplay
from sidequest.renderer.models import RenderResult
from sidequest.renderer.queue import RenderQueue


class GameLoop:
    """Async game loop that coordinates text and image display."""

    def __init__(
        self,
        orchestrator: object,
        renderer: Renderer,
        console: Console,
    ) -> None:
        self._orchestrator = orchestrator
        self._renderer = renderer
        self._console = console
        self._display = ImageDisplay(console)
        self._render_queue = RenderQueue(renderer, self._on_render_complete)

    async def start(self) -> None:
        """Initialize renderer and start background render worker."""
        await self._renderer.warm_up()
        await self._render_queue.start()

    async def stop(self) -> None:
        """Shutdown renderer and render queue."""
        await self._render_queue.stop()
        await self._renderer.shutdown()
        self._orchestrator.stop()  # type: ignore[attr-defined]

    async def handle_turn(self, player_input: str) -> str:
        """Process one player turn. Returns text response immediately."""
        loop = asyncio.get_running_loop()
        response = await loop.run_in_executor(
            None,
            self._orchestrator.handle_player_input,
            player_input,  # type: ignore[attr-defined]
        )
        return response

    async def _on_render_complete(self, result: RenderResult) -> None:
        """Callback when an image finishes rendering."""
        self._display.show(result)

    async def run(self) -> None:
        """Main loop — read input, process turns, display results."""
        await self.start()
        try:
            while True:
                loop = asyncio.get_running_loop()
                player_input = await loop.run_in_executor(
                    None,
                    lambda: Prompt.ask("\n[bold green]> What do you do?[/bold green]"),
                )
                if player_input.lower() in ("quit", "exit", "q"):
                    break
                response = await self.handle_turn(player_input)
                self._console.print(
                    f"\n[bold yellow]Narrator:[/bold yellow] {response}"
                )
        except KeyboardInterrupt:
            pass
        finally:
            await self.stop()
