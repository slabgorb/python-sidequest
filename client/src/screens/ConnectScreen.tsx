import { useCallback, useEffect, useRef, useState } from "react";
import { AudioEngine } from "@/audio/AudioEngine";

export interface ConnectScreenProps {
  onConnect: (playerName: string, genre: string, world: string) => void;
  genres: string[];
  isConnecting?: boolean;
  error?: string | null;
}

const STORAGE_KEY = "sidequest-connect";

interface SavedConnectState {
  playerName?: string;
  genre?: string;
  world?: string;
}

function loadSavedState(): SavedConnectState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    return JSON.parse(raw) as SavedConnectState;
  } catch {
    return {};
  }
}

function saveState(playerName: string, genre: string, world: string) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ playerName, genre, world }));
  } catch {
    // localStorage full or unavailable — non-critical
  }
}

export function ConnectScreen({
  onConnect,
  genres,
  isConnecting = false,
  error,
}: ConnectScreenProps) {
  const [saved] = useState(loadSavedState);
  const isInitialMount = useRef(true);
  const [playerName, setPlayerName] = useState(saved.playerName ?? "");
  const [genre, setGenre] = useState(saved.genre ?? "");
  const [world, setWorld] = useState(saved.world ?? "");
  const [worlds, setWorlds] = useState<string[]>([]);
  const [loadingWorlds, setLoadingWorlds] = useState(false);

  const fetchWorlds = useCallback(async (genreName: string, preferredWorld?: string) => {
    if (!genreName) {
      setWorlds([]);
      setWorld("");
      return;
    }
    setLoadingWorlds(true);
    try {
      const res = await fetch("/api/genres");
      const data = await res.json();
      const genreData = data[genreName];
      const worldList: string[] = genreData?.worlds ?? [];
      setWorlds(worldList);
      if (preferredWorld && worldList.includes(preferredWorld)) {
        setWorld(preferredWorld);
      } else if (worldList.length === 1) {
        setWorld(worldList[0]);
      } else {
        setWorld("");
      }
    } catch {
      setWorlds([]);
      setWorld("");
    } finally {
      setLoadingWorlds(false);
    }
  }, []);

  useEffect(() => {
    const preferred = isInitialMount.current ? saved.world : undefined;
    isInitialMount.current = false;
    fetchWorlds(genre, preferred);
  }, [genre, fetchWorlds, saved.world]);

  const canSubmit = playerName.trim() !== "" && genre !== "" && world !== "";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;

    // Unlock AudioContext on this user gesture — browsers require a
    // click/tap before audio can play.
    try {
      await AudioEngine.getInstance().ensureResumed();
    } catch {
      // Audio unlock is best-effort; never block game entry.
    }

    saveState(playerName, genre, world);
    onConnect(playerName, genre, world);
  };

  return (
    <div className="flex items-center justify-center min-h-[80vh]">
      <div className="w-full max-w-md rounded-lg border bg-card p-6 shadow-sm">
        <h2 className="text-2xl font-bold mb-6 text-center">Join Game</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <label htmlFor="player-name" className="text-sm font-medium">
              Player Name
            </label>
            <input
              id="player-name"
              type="text"
              value={playerName}
              onChange={(e) => setPlayerName(e.target.value)}
              placeholder="Enter your name"
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              disabled={isConnecting}
            />
          </div>

          <div className="space-y-2">
            <label htmlFor="genre-select" className="text-sm font-medium">
              Genre
            </label>
            <select
              id="genre-select"
              value={genre}
              onChange={(e) => setGenre(e.target.value)}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              disabled={isConnecting}
            >
              <option value="">Select a genre…</option>
              {genres.map((g) => (
                <option key={g} value={g}>
                  {g.replace(/_/g, " ")}
                </option>
              ))}
            </select>
          </div>

          {genre && (
            <div className="space-y-2">
              <label htmlFor="world-select" className="text-sm font-medium">
                World
              </label>
              {loadingWorlds ? (
                <p className="text-sm text-muted-foreground">Loading worlds…</p>
              ) : worlds.length === 0 ? (
                <p className="text-sm text-muted-foreground">No worlds available for this genre.</p>
              ) : (
                <select
                  id="world-select"
                  value={world}
                  onChange={(e) => setWorld(e.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  disabled={isConnecting}
                >
                  {worlds.length > 1 && <option value="">Select a world…</option>}
                  {worlds.map((w) => (
                    <option key={w} value={w}>
                      {w.replace(/_/g, " ")}
                    </option>
                  ))}
                </select>
              )}
            </div>
          )}

          {error && (
            <div role="alert" className="text-sm text-destructive">
              {error}
            </div>
          )}

          {isConnecting && (
            <div role="status" className="flex items-center justify-center gap-2 text-sm text-muted-foreground">
              <span className="animate-spin h-4 w-4 border-2 border-current border-t-transparent rounded-full" />
              Connecting…
            </div>
          )}

          <button
            type="submit"
            disabled={!canSubmit || isConnecting}
            className="inline-flex items-center justify-center whitespace-nowrap rounded-md text-sm font-medium h-10 px-4 py-2 w-full bg-primary text-primary-foreground hover:bg-primary/90 disabled:pointer-events-none disabled:opacity-50"
          >
            Connect
          </button>
        </form>
      </div>
    </div>
  );
}
