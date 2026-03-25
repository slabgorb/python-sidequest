import { useEffect, useRef } from "react";
import { MessageType, type GameMessage } from "@/types/protocol";
import type { AudioEngine } from "@/audio/AudioEngine";

type Channel = "music" | "sfx";

const DEFAULT_FADE_MS = 2000;

/**
 * Listens for AUDIO_CUE messages and routes audio playback
 * through AudioEngine's unified mixer channels.
 *
 * Replaces the previous HTMLAudioElement-based implementation
 * to enable unified volume control, ducking, and crossfade.
 */
export function useAudioCue(
  messages: GameMessage[],
  engine: AudioEngine | null,
): void {
  const processedCountRef = useRef(0);

  useEffect(() => {
    if (!engine) return;

    const cues = messages.filter((m) => m.type === MessageType.AUDIO_CUE);

    // Only process new cues since last render
    const newCues = cues.slice(processedCountRef.current);
    processedCountRef.current = cues.length;

    for (const msg of newCues) {
      const { action, cue_type, url } = msg.payload as {
        action: "play" | "stop" | "fade";
        cue_type: Channel;
        url?: string;
      };

      const channel = cue_type ?? "music";

      if (action === "play") {
        if (!url) continue;

        if (channel === "music") {
          engine.playMusic(url, DEFAULT_FADE_MS);
        } else {
          engine.playSfx(url);
        }
      } else if (action === "stop") {
        if (channel === "music") {
          engine.stopMusic();
        }
        // SFX are fire-and-forget; no stop needed
      } else if (action === "fade") {
        if (channel === "music") {
          engine.stopMusic(DEFAULT_FADE_MS);
        }
      }
    }
  }, [messages, engine]);
}
