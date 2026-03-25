import { useEffect, useRef, useCallback, useMemo } from "react";
import { AudioEngine } from "@/audio/AudioEngine";

export function useAudio() {
  const engineRef = useRef<AudioEngine | null>(null);

  if (!engineRef.current) {
    engineRef.current = AudioEngine.getInstance();
  }

  useEffect(() => {
    return () => {
      engineRef.current?.dispose();
    };
  }, []);

  const resume = useCallback(async () => {
    await engineRef.current?.resume();
  }, []);

  const playMusic = useCallback(async (url: string, fadeMs?: number) => {
    await engineRef.current?.playMusic(url, fadeMs);
  }, []);

  const playSfx = useCallback(async (url: string) => {
    await engineRef.current?.playSfx(url);
  }, []);

  const playVoice = useCallback(async (audioData: ArrayBuffer) => {
    await engineRef.current?.playVoice(audioData);
  }, []);

  const setVolume = useCallback(
    (channel: "music" | "sfx" | "voice" | "master", value: number) => {
      engineRef.current?.setVolume(channel, value);
    },
    [],
  );

  return useMemo(
    () => ({
      engine: engineRef.current,
      resume,
      playMusic,
      playSfx,
      playVoice,
      setVolume,
    }),
    [resume, playMusic, playSfx, playVoice, setVolume],
  );
}
