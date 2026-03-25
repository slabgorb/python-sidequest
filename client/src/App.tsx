import { useCallback, useEffect, useRef, useState } from "react";
import { ConnectScreen } from "@/screens/ConnectScreen";
import { NarrativeView } from "@/screens/NarrativeView";
import InputBar from "@/components/InputBar";
import { CharacterCreation, type CreationScene } from "@/components/CharacterCreation/CharacterCreation";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { ThemeProvider } from "@/providers/ThemeProvider";
import { useGameSocket } from "@/hooks/useGameSocket";
import { useGenreTheme } from "@/hooks/useGenreTheme";
import { useAudioCue } from "@/hooks/useAudioCue";
import { useAudio } from "@/hooks/useAudio";
import { decodeVoiceFrame, isVoiceAudioFrame } from "@/hooks/useVoicePlayback";
import { MessageType, type GameMessage } from "@/types/protocol";

type SessionPhase = "connect" | "creation" | "game";

function GameView({ messages, send, addMessage, disconnected, thinking, engine }: {
  messages: GameMessage[];
  send: (message: GameMessage) => void;
  addMessage: (message: GameMessage) => void;
  disconnected: boolean;
  thinking: boolean;
  engine: ReturnType<typeof useAudio>["engine"];
}) {
  useAudioCue(messages, engine);

  const handleSend = useCallback(
    (text: string, aside: boolean) => {
      const msg: GameMessage = {
        type: MessageType.PLAYER_ACTION,
        payload: { action: text, aside },
        player_id: "",
      };
      addMessage(msg);
      send(msg);
    },
    [send, addMessage],
  );

  return (
    <div data-testid="game-view" className="flex flex-col flex-1 min-h-0">
      <NarrativeView messages={messages} thinking={thinking} />
      <div className="border-t border-border/50 px-4 py-4 mb-2 bg-card/50">
        <InputBar onSend={handleSend} disabled={disconnected || thinking} thinking={thinking} />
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
  const [genres, setGenres] = useState<string[]>([]);
  const [thinking, setThinking] = useState(false);
  const sessionPhaseRef = useRef<SessionPhase>("connect");

  // Fetch available genres from the server — never hardcode
  useEffect(() => {
    fetch("/api/genres")
      .then((res) => res.json())
      .then((data) => setGenres(Object.keys(data).sort()))
      .catch(() => setGenres([]));
  }, []);

  // Audio engine — unified mixer for TTS, music, SFX
  const audio = useAudio();

  // Route binary WebSocket frames (TTS voice) through AudioEngine
  const handleBinaryMessage = useCallback(
    (data: ArrayBuffer) => {
      if (!audio.engine) return;
      if (!isVoiceAudioFrame(data)) return;

      const { audioData } = decodeVoiceFrame(data);
      // Convert PCM s16le to float32 for Web Audio
      const aligned = new ArrayBuffer(audioData.byteLength);
      new Uint8Array(aligned).set(new Uint8Array(audioData));
      const s16 = new Int16Array(aligned);
      const float32Data = new Float32Array(s16.length);
      for (let i = 0; i < s16.length; i++) {
        float32Data[i] = s16[i] / 32768;
      }

      if (float32Data.length === 0) return;

      // Create an AudioBuffer-compatible ArrayBuffer and route through AudioEngine
      // AudioEngine.playVoice expects decodable audio data, but we have raw PCM.
      // We need to pass the raw float32 samples. Use playVoice with the aligned buffer.
      audio.engine.playVoice(aligned);
    },
    [audio.engine],
  );

  // Genre theme CSS must process in ALL phases, not just game view
  useGenreTheme(messages);

  const handleMessage = useCallback((msg: GameMessage) => {
    // Thinking indicator: show on THINKING, hide on first content
    if (msg.type === MessageType.THINKING) {
      setThinking(true);
      return;
    }
    if (msg.type === MessageType.NARRATION_CHUNK || msg.type === MessageType.NARRATION || msg.type === MessageType.NARRATION_END) {
      setThinking(false);
    }

    if (msg.type === MessageType.SESSION_EVENT) {
      const event = msg.payload.event as string;
      if (event === "connected" && !msg.payload.has_character) {
        sessionPhaseRef.current = "creation";
        setSessionPhase("creation");
      } else if (event === "ready") {
        sessionPhaseRef.current = "game";
        setSessionPhase("game");
      }
      // Let theme_css events through to the messages array for useGenreTheme
      if (event !== "theme_css") return;
    }

    if (msg.type === MessageType.CHARACTER_CREATION) {
      // Ignore creation messages if already in game phase
      if (sessionPhaseRef.current === "game") return;

      const phase = msg.payload.phase as string;
      if (phase === "scene" || phase === "confirmation") {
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
    onBinaryMessage: handleBinaryMessage,
  });

  const handleConnect = useCallback(
    (playerName: string, genre: string, world: string) => {
      // Unlock audio on user gesture (required by browsers)
      audio.engine?.ensureResumed();
      connect();
      setConnected(true);
      setTimeout(() => {
        send({
          type: MessageType.SESSION_EVENT,
          payload: { event: "connect", player_name: playerName, genre, world },
          player_id: "",
        });
      }, 300);
    },
    [connect, send, audio.engine],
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
      {sessionPhase !== "game" && (
        <header className="border-b border-border/50 px-4 py-3">
          <h1 className="text-lg font-bold tracking-tight">Sidequest</h1>
        </header>
      )}
      <main className="flex flex-col flex-1 min-h-0">
        {sessionPhase === "connect" && (
          <ErrorBoundary name="Connect">
            <ConnectScreen
              onConnect={handleConnect}
              genres={genres}
              isConnecting={isConnecting}
              error={socketError}
            />
          </ErrorBoundary>
        )}
        {sessionPhase === "creation" && (
          <ErrorBoundary name="Character Creation">
            <CharacterCreation
              scene={creationScene}
              loading={creationLoading}
              onRespond={handleCreationRespond}
            />
          </ErrorBoundary>
        )}
        {sessionPhase === "game" && (
          <ErrorBoundary name="Game">
            <GameView
              messages={gameMessages}
              send={send}
              addMessage={(msg) => setMessages((prev) => [...prev, msg])}
              disconnected={readyState !== WebSocket.OPEN}
              thinking={thinking}
              engine={audio.engine}
            />
          </ErrorBoundary>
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
