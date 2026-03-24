import { useCallback, useRef, useState } from "react";
import { ConnectScreen } from "@/screens/ConnectScreen";
import { NarrativeView } from "@/screens/NarrativeView";
import InputBar from "@/components/InputBar";
import { CharacterCreation, type CreationScene } from "@/components/CharacterCreation/CharacterCreation";
import { ThemeProvider } from "@/providers/ThemeProvider";
import { useGameSocket } from "@/hooks/useGameSocket";
import { useGenreTheme } from "@/hooks/useGenreTheme";
import { useAudioCue } from "@/hooks/useAudioCue";
import { MessageType, type GameMessage } from "@/types/protocol";

const GENRES = ["low_fantasy", "road_warrior", "elemental_harmony"];

type SessionPhase = "connect" | "creation" | "game";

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
    <div data-testid="game-view" className="flex flex-col flex-1 min-h-0">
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
  const [sessionPhase, setSessionPhase] = useState<SessionPhase>("connect");
  const [creationScene, setCreationScene] = useState<CreationScene | null>(null);
  const [creationLoading, setCreationLoading] = useState(false);
  const [character, setCharacter] = useState<Record<string, unknown> | null>(null);
  const sessionPhaseRef = useRef<SessionPhase>("connect");

  const handleMessage = useCallback((msg: GameMessage) => {
    if (msg.type === MessageType.SESSION_EVENT) {
      const event = msg.payload.event as string;
      if (event === "connected" && !msg.payload.has_character) {
        sessionPhaseRef.current = "creation";
        setSessionPhase("creation");
      } else if (event === "ready") {
        sessionPhaseRef.current = "game";
        setSessionPhase("game");
      }
      return;
    }

    if (msg.type === MessageType.CHARACTER_CREATION) {
      // Ignore creation messages if already in game phase
      if (sessionPhaseRef.current === "game") return;

      const phase = msg.payload.phase as string;
      if (phase === "scene") {
        setCreationScene(msg.payload as unknown as CreationScene);
        setCreationLoading(false);
      } else if (phase === "complete") {
        const charData = msg.payload.character as Record<string, unknown>;
        setCharacter(charData);
        setCreationScene(null);
        setCreationLoading(false);
        sessionPhaseRef.current = "game";
        setSessionPhase("game");
      }
      return;
    }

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

  const handleCreationRespond = useCallback(
    (payload: Record<string, unknown>) => {
      send({
        type: MessageType.CHARACTER_CREATION,
        payload,
        player_id: "",
      });
      setCreationLoading(true);
    },
    [send],
  );

  const isConnecting = connected && readyState !== WebSocket.OPEN;
  const socketError = error ? "Connection failed. Is the game server running?" : null;

  // Build game messages including character info
  const gameMessages = character
    ? [
        ...messages,
      ]
    : messages;

  return (
    <div data-testid="app" className="min-h-screen flex flex-col bg-background text-foreground">
      <header className="border-b px-4 py-3">
        <h1 className="text-xl font-bold">Sidequest</h1>
      </header>
      <main className="flex flex-col flex-1 min-h-0">
        {sessionPhase === "connect" && (
          <ConnectScreen
            onConnect={handleConnect}
            genres={GENRES}
            isConnecting={isConnecting}
            error={socketError}
          />
        )}
        {sessionPhase === "creation" && (
          <CharacterCreation
            scene={creationScene}
            loading={creationLoading}
            onRespond={handleCreationRespond}
          />
        )}
        {sessionPhase === "game" && (
          <GameView
            messages={gameMessages}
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
