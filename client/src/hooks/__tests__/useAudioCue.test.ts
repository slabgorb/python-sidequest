import { renderHook } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { useAudioCue } from "@/hooks/useAudioCue";
import { MessageType, type GameMessage } from "@/types/protocol";

// ---------------------------------------------------------------------------
// Audio mock
// ---------------------------------------------------------------------------

interface MockAudio {
  src: string;
  volume: number;
  play: ReturnType<typeof vi.fn>;
  pause: ReturnType<typeof vi.fn>;
  load: ReturnType<typeof vi.fn>;
}

let audioInstances: MockAudio[];

function createMockAudio(): MockAudio {
  const instance: MockAudio = {
    src: "",
    volume: 1,
    play: vi.fn().mockResolvedValue(undefined),
    pause: vi.fn(),
    load: vi.fn(),
  };
  audioInstances.push(instance);
  return instance;
}

beforeEach(() => {
  audioInstances = [];
  vi.stubGlobal("Audio", vi.fn().mockImplementation(() => createMockAudio()));
});

// ---------------------------------------------------------------------------
// Fixtures
// ---------------------------------------------------------------------------

function makeAudioCue(
  action: "play" | "stop" | "fade",
  cueType: "music" | "sfx" = "music",
  url?: string,
  volume?: number,
): GameMessage {
  return {
    type: MessageType.AUDIO_CUE,
    payload: {
      action,
      cue_type: cueType,
      ...(url !== undefined ? { url } : {}),
      ...(volume !== undefined ? { volume } : {}),
    },
    player_id: "server",
  };
}

function makeNarration(text: string): GameMessage {
  return {
    type: MessageType.NARRATION,
    payload: { text },
    player_id: "server",
  };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("useAudioCue", () => {
  it("does nothing when messages array is empty", () => {
    renderHook(() => useAudioCue([]));

    expect(audioInstances).toHaveLength(0);
  });

  it("plays audio when AUDIO_CUE with action=play is received", () => {
    const msg = makeAudioCue("play", "music", "/genre/low_fantasy/audio/tavern.mp3", 0.8);

    renderHook(() => useAudioCue([msg]));

    expect(audioInstances.length).toBeGreaterThanOrEqual(1);
    const audio = audioInstances[0];
    expect(audio.src).toBe("/genre/low_fantasy/audio/tavern.mp3");
    expect(audio.play).toHaveBeenCalled();
  });

  it("sets volume from payload", () => {
    const msg = makeAudioCue("play", "music", "/genre/low_fantasy/audio/tavern.mp3", 0.5);

    renderHook(() => useAudioCue([msg]));

    expect(audioInstances.length).toBeGreaterThanOrEqual(1);
    expect(audioInstances[0].volume).toBe(0.5);
  });

  it("stops audio when AUDIO_CUE with action=stop is received", () => {
    const playMsg = makeAudioCue("play", "music", "/genre/low_fantasy/audio/tavern.mp3");
    const stopMsg = makeAudioCue("stop", "music");

    const { rerender } = renderHook(({ msgs }) => useAudioCue(msgs), {
      initialProps: { msgs: [playMsg] },
    });

    // Now stop
    rerender({ msgs: [playMsg, stopMsg] });

    const audio = audioInstances[0];
    expect(audio.pause).toHaveBeenCalled();
  });

  it("handles music and sfx as separate channels", () => {
    const musicMsg = makeAudioCue("play", "music", "/audio/music.mp3", 0.7);
    const sfxMsg = makeAudioCue("play", "sfx", "/audio/sfx.mp3", 1.0);

    renderHook(() => useAudioCue([musicMsg, sfxMsg]));

    // Should have created at least 2 audio instances (one per channel)
    expect(audioInstances.length).toBeGreaterThanOrEqual(2);

    const srcs = audioInstances.map((a) => a.src);
    expect(srcs).toContain("/audio/music.mp3");
    expect(srcs).toContain("/audio/sfx.mp3");

    // Both should be playing
    for (const audio of audioInstances) {
      expect(audio.play).toHaveBeenCalled();
    }
  });

  it("ignores non-AUDIO_CUE messages", () => {
    const narration = makeNarration("The wind howls.");

    renderHook(() => useAudioCue([narration]));

    expect(audioInstances).toHaveLength(0);
  });

  it("handles missing URL gracefully (no crash)", () => {
    const msg = makeAudioCue("play", "music", undefined, 0.8);

    // Should not throw
    expect(() => {
      renderHook(() => useAudioCue([msg]));
    }).not.toThrow();

    // Should not attempt to play without a URL
    for (const audio of audioInstances) {
      expect(audio.play).not.toHaveBeenCalled();
    }
  });

  it("fade action reduces volume or stops playback", () => {
    const playMsg = makeAudioCue("play", "music", "/audio/ambient.mp3", 0.8);
    const fadeMsg = makeAudioCue("fade", "music");

    const { rerender } = renderHook(({ msgs }) => useAudioCue(msgs), {
      initialProps: { msgs: [playMsg] },
    });

    rerender({ msgs: [playMsg, fadeMsg] });

    const audio = audioInstances[0];
    // After fade, volume should be reduced or audio should be paused
    const volumeReduced = audio.volume < 0.8;
    const paused = audio.pause.mock.calls.length > 0;
    expect(volumeReduced || paused).toBe(true);
  });
});
