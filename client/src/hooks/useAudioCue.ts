import { useEffect, useRef } from "react";
import { MessageType, type GameMessage } from "@/types/protocol";

type Channel = "music" | "sfx";

interface ChannelState {
  audio: HTMLAudioElement;
  url: string;
}

/**
 * Listens for AUDIO_CUE messages and manages audio playback
 * across music and sfx channels.
 */
export function useAudioCue(messages: GameMessage[]): void {
  const channelsRef = useRef<Map<Channel, ChannelState>>(new Map());
  const processedCountRef = useRef(0);

  useEffect(() => {
    const cues = messages.filter((m) => m.type === MessageType.AUDIO_CUE);

    // Only process new cues since last render
    const newCues = cues.slice(processedCountRef.current);
    processedCountRef.current = cues.length;

    for (const msg of newCues) {
      const { action, cue_type, url, volume } = msg.payload as {
        action: "play" | "stop" | "fade";
        cue_type: Channel;
        url?: string;
        volume?: number;
      };

      const channel = cue_type ?? "music";

      if (action === "play") {
        if (!url) continue;

        // Stop existing audio on this channel
        const existing = channelsRef.current.get(channel);
        if (existing) {
          existing.audio.pause();
        }

        // Use Audio as a factory — compatible with test mocks
        const AudioCtor = globalThis.Audio as unknown as () => HTMLAudioElement;
        const audio = AudioCtor();
        audio.src = url;
        audio.volume = volume ?? 1;
        audio.play();

        channelsRef.current.set(channel, { audio, url });
      } else if (action === "stop") {
        const existing = channelsRef.current.get(channel);
        if (existing) {
          existing.audio.pause();
          channelsRef.current.delete(channel);
        }
      } else if (action === "fade") {
        const existing = channelsRef.current.get(channel);
        if (existing) {
          existing.audio.volume = 0;
          existing.audio.pause();
          channelsRef.current.delete(channel);
        }
      }
    }
  }, [messages]);
}
