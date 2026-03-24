import { useCallback, useState } from "react";
import { ConnectScreen } from "@/screens/ConnectScreen";
import { NarrativeView } from "@/screens/NarrativeView";
import InputBar from "@/components/InputBar";
import { ThemeProvider } from "@/providers/ThemeProvider";
import { useGameSocket } from "@/hooks/useGameSocket";
import { useGenreTheme } from "@/hooks/useGenreTheme";
import { useAudioCue } from "@/hooks/useAudioCue";
import { MessageType, type GameMessage } from "@/types/protocol";

const GENRES = ["low_fantasy", "road_warrior", "elemental_harmony"];

function GameView({ messages, send, disconnected }: {
  messages: GameMessage[];
  send: (message: GameMessage) => void;
  disconnected: boolean;
}) {
  useGenreTheme(messages);
  useAudioCue(messages);

  const handleSend = useCallback(
    (text: string, aside: boolean) => {
      send({
        type: MessageType.PLAYER_ACTION,
        payload: { text, aside },
        player_id: "",
      });
    },
    [send],
  );

  return (
    <div className="flex flex-col flex-1 min-h-0">
      <NarrativeView messages={messages} />
      <div className="border-t p-3">
        <InputBar onSend={handleSend} disabled={disconnected} />
      </div>
    </div>
  );
}

function AppInner() {
  const [messages, setMessages] = useState<GameMessage[]>([]);
  const [connected, setConnected] = useState(false);

  const handleMessage = useCallback((msg: GameMessage) => {
    setMessages((prev) => [...prev, msg]);
  }, []);

  const { connect, send, readyState, error } = useGameSocket({
    url: `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}/ws`,
    onMessage: handleMessage,
  });

  const handleConnect = useCallback(
    (playerName: string, genre: string) => {
      connect();
      setConnected(true);
      // Send a join event once the socket is ready — small delay for the
      // WebSocket handshake to complete. In a production app this would
      // await onopen, but for the POC this is fine.
      setTimeout(() => {
        send({
          type: MessageType.SESSION_EVENT,
          payload: { event: "join", player_name: playerName, genre },
          player_id: "",
        });
      }, 300);
    },
    [connect, send],
  );

  const isConnecting = connected && readyState !== WebSocket.OPEN;
  const socketError = error ? "Connection failed. Is the game server running?" : null;

  return (
    <div data-testid="app" className="min-h-screen flex flex-col bg-background text-foreground">
      <header className="border-b px-4 py-3">
        <h1 className="text-xl font-bold">Sidequest</h1>
      </header>
      <main className="flex flex-col flex-1 min-h-0">
        {!connected ? (
          <ConnectScreen
            onConnect={handleConnect}
            genres={GENRES}
            isConnecting={isConnecting}
            error={socketError}
          />
        ) : (
          <GameView
            messages={messages}
            send={send}
            disconnected={readyState !== WebSocket.OPEN}
          />
        )}
      </main>
    </div>
  );
}

function App() {
  return (
    <ThemeProvider>
      <AppInner />
    </ThemeProvider>
  );
}

export default App;
