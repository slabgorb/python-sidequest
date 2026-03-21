#!/usr/bin/env python3
"""Test script to exercise the renderer daemon and media pipelines.

Run the daemon first:  python3 -m sidequest.media.daemon --warmup
Then run this script:  python3 test_media_pipeline.py
"""

import asyncio
import json
import sys
import time
from pathlib import Path

import pytest


SOCKET_PATH = Path("/tmp/sidequest-renderer.sock")


async def send_request(reader, writer, method, params=None, timeout=120.0):
    """Send a JSON-line request and get the response."""
    import uuid
    req_id = uuid.uuid4().hex[:8]
    req = {"id": req_id, "method": method, "params": params or {}}
    writer.write((json.dumps(req) + "\n").encode())
    await writer.drain()
    raw = await asyncio.wait_for(reader.readline(), timeout=timeout)
    return json.loads(raw.decode())


@pytest.mark.asyncio
async def test_daemon():
    """Test the renderer daemon with real render requests."""
    print("=" * 60)
    print("RENDERER DAEMON TEST")
    print("=" * 60)

    if not SOCKET_PATH.exists():
        print("ERROR: Daemon not running. Start it with:")
        print("  python3 -m sidequest.media.daemon --warmup")
        return False

    reader, writer = await asyncio.open_unix_connection(str(SOCKET_PATH))

    # 1. Ping
    print("\n[1] Ping...")
    resp = await send_request(reader, writer, "ping")
    ok = resp.get("result", {}).get("status") == "ok"
    print(f"    {'PASS' if ok else 'FAIL'}: {resp}")

    # 2. Status
    print("\n[2] Status...")
    resp = await send_request(reader, writer, "status")
    status = resp.get("result", {})
    print(f"    SDXL: {status.get('sdxl', '?')}")
    print(f"    Flux: {status.get('flux', '?')}")

    # 3. SDXL render — landscape
    print("\n[3] SDXL Landscape render...")
    start = time.monotonic()
    resp = await send_request(reader, writer, "render", {
        "tier": "landscape",
        "subject": "A medieval town at dusk, standing stones glowing on a hill above, refugee camps with small fires below the walls",
        "mood": "ominous, atmospheric",
        "location": "Millhaven",
        "tags": ["atmosphere", "location"],
    })
    elapsed = time.monotonic() - start
    if "result" in resp:
        result = resp["result"]
        path = result.get("image_path", "")
        print(f"    PASS: {result.get('width')}x{result.get('height')} in {result.get('elapsed_ms', 0)}ms")
        print(f"    Path: {path}")
        if Path(path).exists():
            size_kb = Path(path).stat().st_size / 1024
            print(f"    File: {size_kb:.0f} KB")
    else:
        print(f"    FAIL: {resp.get('error', resp)}")

    # 4. SDXL render — scene illustration
    print("\n[4] SDXL Scene Illustration render...")
    start = time.monotonic()
    resp = await send_request(reader, writer, "render", {
        "tier": "scene_illustration",
        "subject": "A woman crouched beside a dark ward stone on a stone wall, pale blue runes faded, night sky above",
        "mood": "mystical, tense",
        "location": "Millhaven East Wall",
        "tags": ["magic", "character"],
    })
    elapsed = time.monotonic() - start
    if "result" in resp:
        result = resp["result"]
        print(f"    PASS: {result.get('width')}x{result.get('height')} in {result.get('elapsed_ms', 0)}ms")
        print(f"    Path: {result.get('image_path', '')}")
    else:
        print(f"    FAIL: {resp.get('error', resp)}")

    # 5. SDXL render — portrait
    print("\n[5] SDXL Portrait render...")
    start = time.monotonic()
    resp = await send_request(reader, writer, "render", {
        "tier": "portrait",
        "subject": "A weathered swordsman in worn leather armor, dark hair, determined eyes, amulet glowing faintly at his chest",
        "mood": "dramatic",
        "tags": ["character"],
    })
    elapsed = time.monotonic() - start
    if "result" in resp:
        result = resp["result"]
        print(f"    PASS: {result.get('width')}x{result.get('height')} in {result.get('elapsed_ms', 0)}ms")
        print(f"    Path: {result.get('image_path', '')}")
    else:
        print(f"    FAIL: {resp.get('error', resp)}")

    # 6. SDXL render — tactical sketch
    print("\n[6] SDXL Tactical Sketch render...")
    start = time.monotonic()
    resp = await send_request(reader, writer, "render", {
        "tier": "tactical_sketch",
        "subject": "Two bandits ambush a swordsman on a narrow bridge over a ravine",
        "mood": "tense",
        "tags": ["combat"],
    })
    elapsed = time.monotonic() - start
    if "result" in resp:
        result = resp["result"]
        print(f"    PASS: {result.get('width')}x{result.get('height')} in {result.get('elapsed_ms', 0)}ms")
        print(f"    Path: {result.get('image_path', '')}")
    else:
        print(f"    FAIL: {resp.get('error', resp)}")

    # 7. Flux render — cartography
    print("\n[7] Flux Cartography render...")
    start = time.monotonic()
    resp = await send_request(reader, writer, "render", {
        "tier": "cartography",
        "subject": "Map of The Shattered Reach, showing Millhaven at a crossroads, Ashwood to the west, mountains to the north, river running south",
        "mood": "atmospheric",
        "tags": ["location"],
    })
    elapsed = time.monotonic() - start
    if "result" in resp:
        result = resp["result"]
        print(f"    PASS: {result.get('width')}x{result.get('height')} in {result.get('elapsed_ms', 0)}ms")
        print(f"    Path: {result.get('image_path', '')}")
    else:
        print(f"    FAIL: {resp.get('error', resp)}")

    # 8. Flux render — text overlay
    print("\n[8] Flux Text Overlay render...")
    start = time.monotonic()
    resp = await send_request(reader, writer, "render", {
        "tier": "text_overlay",
        "subject": "Chapter Three: The Standing Stones",
        "mood": "dramatic",
        "tags": ["atmosphere"],
    })
    elapsed = time.monotonic() - start
    if "result" in resp:
        result = resp["result"]
        print(f"    PASS: {result.get('width')}x{result.get('height')} in {result.get('elapsed_ms', 0)}ms")
        print(f"    Path: {result.get('image_path', '')}")
    else:
        print(f"    FAIL: {resp.get('error', resp)}")

    writer.close()

    print("\n" + "=" * 60)
    print("DONE — check the image paths above to view results")
    print("=" * 60)
    return True


@pytest.mark.asyncio
async def test_scene_interpreter():
    """Test scene interpreter cue extraction."""
    print("\n" + "=" * 60)
    print("SCENE INTERPRETER TEST")
    print("=" * 60)

    from sidequest.scene_interpreter import SceneInterpreter
    from sidequest.game.state import GameState

    state = GameState()
    state.location = "Millhaven East Wall"

    interp = SceneInterpreter(genre_pack=None)

    narratives = [
        ("Location change", "You step through the east gate into the ruined courtyard. Broken statues line the walls."),
        ("Combat", "The bandit lunges at you with a rusty blade. You draw your sword and parry."),
        ("Character intro", "A tall woman in dark armor with a scar across her face steps from the shadows."),
        ("Atmosphere", "Fog rolls in from the river, and the torchlight flickers against the ancient stones."),
        ("Magic", "The arcane glyph shimmers, and a portal of divine radiance opens before you."),
        ("Dialogue only", '"We should leave," Drell mutters. "Before they find us," he whispers.'),
        ("Mixed", "You enter the tavern. A dwarf in battered plate armor sits alone, his axe leaning against the table. Shadows flicker across the room."),
    ]

    for label, text in narratives:
        cues = interp.interpret(text, state)
        if cues:
            for c in cues:
                print(f"  PASS [{label}]: tier={c.tier.value} subject={c.subject[:60]}")
        else:
            print(f"  MISS [{label}]: no cues extracted")
        # Reset cooldown between tests
        interp.location_cooldown_remaining = 0
        interp.last_rendered_location = None

    return True


async def main():
    await test_scene_interpreter()
    await test_daemon()


if __name__ == "__main__":
    asyncio.run(main())
