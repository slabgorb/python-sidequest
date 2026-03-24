import { useState, useCallback, useEffect, type ChangeEvent } from "react";

const STORAGE_KEY = "sq-audio-volumes";

export interface AudioStatusProps {
  nowPlaying: { title: string; mood: string } | null;
  volumes: { music: number; sfx: number; voice: number };
  muted: { music: boolean; sfx: boolean; voice: boolean };
  onVolumeChange: (channel: string, value: number) => void;
  onMuteToggle: (channel: string) => void;
}

const CHANNELS = ["music", "sfx", "voice"] as const;
type Channel = (typeof CHANNELS)[number];

function persistToStorage(
  volumes: Record<Channel, number>,
  muted: Record<Channel, boolean>,
) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...volumes, muted }));
}

export function AudioStatus({
  nowPlaying,
  volumes,
  muted,
  onVolumeChange,
  onMuteToggle,
}: AudioStatusProps) {
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) {
      const parsed = JSON.parse(saved);
      for (const ch of CHANNELS) {
        if (typeof parsed[ch] === "number" && parsed[ch] !== volumes[ch]) {
          onVolumeChange(ch, parsed[ch]);
        }
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleVolumeInput = useCallback(
    (channel: Channel, e: ChangeEvent<HTMLInputElement>) => {
      const normalized = Number(e.target.value) / 100;
      onVolumeChange(channel, normalized);
      const updated = { ...volumes, [channel]: normalized };
      persistToStorage(updated, muted);
    },
    [onVolumeChange, volumes, muted],
  );

  const handleMuteClick = useCallback(
    (channel: Channel) => {
      onMuteToggle(channel);
      persistToStorage(volumes, muted);
    },
    [onMuteToggle, volumes, muted],
  );

  return (
    <div
      data-testid="audio-status"
      data-expanded={String(expanded)}
      className="audio-status"
      style={{
        position: "fixed",
        bottom: 0,
        left: 0,
        right: 0,
        background: "var(--surface)",
        color: "var(--text-muted)",
      }}
      onClick={() => setExpanded((prev) => !prev)}
    >
      {nowPlaying && (
        <div data-testid="now-playing" className="now-playing">
          <span>{nowPlaying.title}</span>
          <span data-testid="mood-badge" className="mood-badge">
            {nowPlaying.mood}
          </span>
        </div>
      )}

      {CHANNELS.map((ch) => (
        <div
          key={ch}
          data-testid={`volume-slider-${ch}`}
          className="volume-slider"
        >
          <label>{ch}</label>
          <input
            type="range"
            min="0"
            max="100"
            value={Math.round(volumes[ch] * 100)}
            aria-label={`${ch} volume`}
            style={{ accentColor: "var(--accent)" }}
            onChange={(e) => handleVolumeInput(ch, e)}
            onInput={(e) =>
              handleVolumeInput(ch, e as ChangeEvent<HTMLInputElement>)
            }
            onClick={(e) => e.stopPropagation()}
          />
        </div>
      ))}

      {CHANNELS.map((ch) => (
        <button
          key={ch}
          data-testid={`mute-btn-${ch}`}
          data-muted={String(muted[ch])}
          aria-label={`Mute ${ch}`}
          onClick={(e) => {
            e.stopPropagation();
            handleMuteClick(ch);
          }}
        >
          {muted[ch] ? "🔇" : "🔊"}
        </button>
      ))}
    </div>
  );
}
