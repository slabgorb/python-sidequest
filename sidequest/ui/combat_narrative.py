"""Combat narrative formatting — Rich markup for combat events."""

from __future__ import annotations


def format_damage(amount: int) -> str:
    """Format damage with red Rich markup and minus sign."""
    return f"[red bold]-{amount} HP[/red bold]"


def format_healing(amount: int) -> str:
    """Format healing with green Rich markup and plus sign."""
    return f"[green bold]+{amount} HP[/green bold]"


def format_indicator(indicator_type: str) -> str:
    """Format a combat indicator (crit/miss/dodge) with appropriate styling."""
    if indicator_type == "crit":
        return "[yellow bold]*** CRITICAL HIT ***[/yellow bold]"
    if indicator_type == "miss":
        return "[dim]Miss[/dim]"
    if indicator_type == "dodge":
        return "[cyan]Dodged![/cyan]"
    return indicator_type


def format_combat_event(event: dict) -> str:
    """Format a combat event dict into styled Rich markup text."""
    event_type = event.get("type", "")
    result = event.get("result", "")

    if event_type == "attack":
        attacker = event.get("attacker", "Unknown")
        target = event.get("target", "Unknown")

        if result == "crit":
            damage = event.get("damage", 0)
            return (
                f"{format_indicator('crit')} "
                f"{attacker} strikes {target} for {format_damage(damage)}!"
            )
        if result == "hit":
            damage = event.get("damage", 0)
            return (
                f"{attacker} hits {target} for {format_damage(damage)}"
            )
        if result == "miss":
            return f"[dim]{attacker} attacks {target} — Miss[/dim]"
        if result == "dodge":
            return f"[cyan]{target} dodges {attacker}'s attack![/cyan]"

    return str(event)
