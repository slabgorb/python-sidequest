import { useCallback, useRef, useState } from "react";
import type { GameMessage } from "@/types/protocol";

export interface UseGameSocketOptions {
  url: string;
  onMessage?: (message: GameMessage) => void;
  onError?: (error: Event) => void;
}

export interface UseGameSocketReturn {
  readyState: number;
  connect: () => void;
  disconnect: () => void;
  send: (message: GameMessage) => void;
  error: Event | null;
}

const INITIAL_BACKOFF_MS = 1000;

export function useGameSocket({
  url,
  onMessage,
  onError,
}: UseGameSocketOptions): UseGameSocketReturn {
  const [readyState, setReadyState] = useState<number>(WebSocket.CLOSED);
  const [error, setError] = useState<Event | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const intentionalCloseRef = useRef(false);

  const cleanup = useCallback(() => {
    if (reconnectTimerRef.current !== null) {
      clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
  }, []);

  const createSocket = useCallback(() => {
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      setReadyState(WebSocket.OPEN);
      setError(null);
    };

    ws.onmessage = (ev: MessageEvent) => {
      if (ev.data instanceof Blob) {
        // Binary frame: 4-byte header length (BE uint32) + JSON header + PCM s16le audio @ 24kHz mono
        // Parse header to get message type, then decode PCM and play through Web Audio API
        ev.data.arrayBuffer().then((buf) => {
          const view = new DataView(buf);
          const headerLen = view.getUint32(0, false); // big-endian
          const headerBytes = new Uint8Array(buf, 4, headerLen);
          const header = JSON.parse(new TextDecoder().decode(headerBytes));

          // Copy audio bytes to aligned buffer (header may not end on 2-byte boundary)
          const audioOffset = 4 + headerLen;
          const audioBytes = new Uint8Array(buf, audioOffset);
          const aligned = new ArrayBuffer(audioBytes.length);
          new Uint8Array(aligned).set(audioBytes);
          // Server sends PCM s16le (signed 16-bit LE) — convert to float32 for Web Audio
          const s16 = new Int16Array(aligned);
          const audioData = new Float32Array(s16.length);
          for (let i = 0; i < s16.length; i++) {
            audioData[i] = s16[i] / 32768;
          }

          if (audioData.length === 0) return;

          // Play PCM s16le (converted to float32) @ 24kHz mono via Web Audio API
          const ctx = new AudioContext({ sampleRate: 24000 });
          const audioBuffer = ctx.createBuffer(1, audioData.length, 24000);
          audioBuffer.getChannelData(0).set(audioData);
          const source = ctx.createBufferSource();
          source.buffer = audioBuffer;
          source.connect(ctx.destination);
          source.onended = () => ctx.close();
          source.start();
        }).catch((err) => {
          console.error("Binary frame decode failed:", err);
        });
        return;
      }
      const parsed = JSON.parse(ev.data as string) as GameMessage;
      onMessage?.(parsed);
    };

    ws.onerror = (ev: Event) => {
      setError(ev);
      onError?.(ev);
    };

    ws.onclose = (ev: CloseEvent) => {
      setReadyState(WebSocket.CLOSED);

      if (!intentionalCloseRef.current && ev.code !== 1000) {
        reconnectTimerRef.current = setTimeout(() => {
          createSocket();
        }, INITIAL_BACKOFF_MS);
      }
    };
  }, [url, onMessage, onError]);

  const connect = useCallback(() => {
    cleanup();
    intentionalCloseRef.current = false;
    createSocket();
  }, [createSocket, cleanup]);

  const disconnect = useCallback(() => {
    cleanup();
    intentionalCloseRef.current = true;
    wsRef.current?.close();
  }, [cleanup]);

  const send = useCallback((message: GameMessage) => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(message));
    } else {
      // Queue the message and send when socket opens
      const check = setInterval(() => {
        const w = wsRef.current;
        if (w && w.readyState === WebSocket.OPEN) {
          clearInterval(check);
          w.send(JSON.stringify(message));
        }
      }, 50);
      // Give up after 5 seconds
      setTimeout(() => clearInterval(check), 5000);
    }
  }, []);

  return { connect, disconnect, send, readyState, error };
}
