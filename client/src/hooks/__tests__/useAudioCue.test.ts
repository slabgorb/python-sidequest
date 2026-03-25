import { renderHook } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { useAudioCue } from "@/hooks/useAudioCue";
import { MessageType, type GameMessage } from "@/types/protocol";
import {
  installWebAudioMock,
  installLocalStorageMock,
  type MockAudioContext,
} from "@/audio/__tests__/web-audio-mock";
import { AudioEngine } from "@/audio/AudioEngine";

// ---------------------------------------------------------------------------
// Setup
// ---------------------------------------------------------------------------

let ctx: MockAudioContext;

beforeEach(() => {
  AudioEngine.resetInstance();
  ctx = installWebAudioMock();
  installLocalStorageMock();
  // Mock fetch for AudioEngine.playMusic/playSfx which call fetch(url)
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
    arrayBuffer: () => Promise.resolve(new ArrayBuffer(1024)),
  }));
});

afterEach(() => {
  AudioEngine.resetInstance();
  vi.unstubAllGlobals();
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
    const engine = new AudioEngine();
    const playMusicSpy = vi.spyOn(engine, "playMusic");
    const playSfxSpy = vi.spyOn(engine, "playSfx");

    renderHook(() => useAudioCue([], engine));

    expect(playMusicSpy).not.toHaveBeenCalled();
    expect(playSfxSpy).not.toHaveBeenCalled();
    engine.dispose();
  });

  it("plays audio when AUDIO_CUE with action=play is received", () => {
    const engine = new AudioEngine();
    const playMusicSpy = vi.spyOn(engine, "playMusic");

    const msg = makeAudioCue("play", "music", "http://localhost/genre/low_fantasy/audio/tavern.mp3", 0.8);

    renderHook(() => useAudioCue([msg], engine));

    expect(playMusicSpy).toHaveBeenCalledWith(
      "http://localhost/genre/low_fantasy/audio/tavern.mp3",
      expect.any(Number),
    );
    engine.dispose();
  });

  it("stops audio when AUDIO_CUE with action=stop is received", () => {
    const engine = new AudioEngine();
    const stopMusicSpy = vi.spyOn(engine, "stopMusic");

    const playMsg = makeAudioCue("play", "music", "http://localhost/genre/low_fantasy/audio/tavern.mp3");
    const stopMsg = makeAudioCue("stop", "music");

    const { rerender } = renderHook(
      ({ msgs }) => useAudioCue(msgs, engine),
      { initialProps: { msgs: [playMsg] } },
    );

    // Now stop
    rerender({ msgs: [playMsg, stopMsg] });

    expect(stopMusicSpy).toHaveBeenCalled();
    engine.dispose();
  });

  it("handles music and sfx as separate channels", () => {
    const engine = new AudioEngine();
    const playMusicSpy = vi.spyOn(engine, "playMusic");
    const playSfxSpy = vi.spyOn(engine, "playSfx");

    const musicMsg = makeAudioCue("play", "music", "http://localhost/audio/music.mp3", 0.7);
    const sfxMsg = makeAudioCue("play", "sfx", "http://localhost/audio/sfx.mp3", 1.0);

    renderHook(() => useAudioCue([musicMsg, sfxMsg], engine));

    expect(playMusicSpy).toHaveBeenCalledWith(
      "http://localhost/audio/music.mp3",
      expect.any(Number),
    );
    expect(playSfxSpy).toHaveBeenCalledWith("http://localhost/audio/sfx.mp3");
    engine.dispose();
  });

  it("ignores non-AUDIO_CUE messages", () => {
    const engine = new AudioEngine();
    const playMusicSpy = vi.spyOn(engine, "playMusic");

    const narration = makeNarration("The wind howls.");

    renderHook(() => useAudioCue([narration], engine));

    expect(playMusicSpy).not.toHaveBeenCalled();
    engine.dispose();
  });

  it("handles missing URL gracefully (no crash)", () => {
    const engine = new AudioEngine();
    const msg = makeAudioCue("play", "music", undefined, 0.8);

    // Should not throw
    expect(() => {
      renderHook(() => useAudioCue([msg], engine));
    }).not.toThrow();
    engine.dispose();
  });

  it("fade action calls stopMusic with fade duration", () => {
    const engine = new AudioEngine();
    const stopMusicSpy = vi.spyOn(engine, "stopMusic");

    const playMsg = makeAudioCue("play", "music", "http://localhost/audio/ambient.mp3", 0.8);
    const fadeMsg = makeAudioCue("fade", "music");

    const { rerender } = renderHook(
      ({ msgs }) => useAudioCue(msgs, engine),
      { initialProps: { msgs: [playMsg] } },
    );

    rerender({ msgs: [playMsg, fadeMsg] });

    expect(stopMusicSpy).toHaveBeenCalledWith(expect.any(Number));
    engine.dispose();
  });

  it("does nothing when engine is null", () => {
    const msg = makeAudioCue("play", "music", "http://localhost/audio/track.mp3");

    // Should not throw when engine is null
    expect(() => {
      renderHook(() => useAudioCue([msg], null));
    }).not.toThrow();
  });
});
