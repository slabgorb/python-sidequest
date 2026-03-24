import { useState } from "react";

export interface ConnectScreenProps {
  onConnect: (playerName: string, genre: string) => void;
  genres: string[];
  isConnecting?: boolean;
  error?: string | null;
}

export function ConnectScreen({
  onConnect,
  genres,
  isConnecting = false,
  error,
}: ConnectScreenProps) {
  const [playerName, setPlayerName] = useState("");
  const [genre, setGenre] = useState("");

  const canSubmit = playerName.trim() !== "" && genre !== "";

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (canSubmit) {
      onConnect(playerName, genre);
    }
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
                  {g}
                </option>
              ))}
            </select>
          </div>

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
