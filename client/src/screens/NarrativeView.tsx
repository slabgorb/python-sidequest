import { useEffect, useRef, useMemo, useCallback } from "react";
import DOMPurify from "dompurify";
import { MessageType, type GameMessage } from "@/types/protocol";

export interface NarrativeViewProps {
  messages: GameMessage[];
}

interface NarrativeSegment {
  kind: "text" | "image" | "separator" | "system" | "turn-status" | "error";
  html?: string;
  url?: string;
  alt?: string;
  caption?: string;
  text?: string;
}

function buildSegments(messages: GameMessage[]): NarrativeSegment[] {
  const segments: NarrativeSegment[] = [];
  let chunkBuffer = "";

  const flushChunks = () => {
    if (chunkBuffer) {
      segments.push({ kind: "text", html: DOMPurify.sanitize(chunkBuffer) });
      chunkBuffer = "";
    }
  };

  for (const msg of messages) {
    switch (msg.type) {
      case MessageType.NARRATION_CHUNK:
        chunkBuffer += msg.payload.text as string;
        break;
      case MessageType.NARRATION_END:
        flushChunks();
        segments.push({ kind: "separator" });
        break;
      case MessageType.NARRATION:
        flushChunks();
        segments.push({
          kind: "text",
          html: DOMPurify.sanitize(msg.payload.text as string),
        });
        break;
      case MessageType.IMAGE:
        flushChunks();
        segments.push({
          kind: "image",
          url: msg.payload.url as string,
          alt: msg.payload.alt as string | undefined,
          caption: msg.payload.caption as string | undefined,
        });
        break;
      case MessageType.SESSION_EVENT: {
        flushChunks();
        const event = msg.payload.event as string;
        const playerName = msg.payload.player_name as string;
        const label =
          event === "join"
            ? `${playerName} joined the session`
            : event === "leave"
              ? `${playerName} left the session`
              : `${playerName}: ${event}`;
        segments.push({ kind: "system", text: label });
        break;
      }
      case MessageType.TURN_STATUS: {
        flushChunks();
        const name = msg.payload.player_name as string;
        const status = msg.payload.status as string;
        segments.push({
          kind: "turn-status",
          text: status === "active" ? `${name}'s turn` : `${name}: ${status}`,
        });
        break;
      }
      case MessageType.ERROR:
        flushChunks();
        segments.push({
          kind: "error",
          text: msg.payload.message as string,
        });
        break;
      case MessageType.CHARACTER_SHEET: {
        flushChunks();
        const charName = msg.payload.name as string;
        const charClass = msg.payload.class as string | undefined;
        const level = msg.payload.level as number | undefined;
        const parts = [charName, charClass, level != null ? `Lv ${level}` : null]
          .filter(Boolean)
          .join(" — ");
        segments.push({ kind: "system", text: parts });
        break;
      }
      default:
        break;
    }
  }

  // Flush any remaining chunks
  flushChunks();

  return segments;
}

export function NarrativeView({ messages }: NarrativeViewProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const autoScrollRef = useRef(true);

  const segments = useMemo(() => buildSegments(messages), [messages]);

  const handleScroll = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    const atBottom = el.scrollTop >= el.scrollHeight - el.clientHeight - 2;
    autoScrollRef.current = atBottom;
  }, []);

  useEffect(() => {
    const el = scrollRef.current;
    if (el && autoScrollRef.current) {
      el.scrollTop = el.scrollHeight - el.clientHeight;
    }
  }, [segments]);

  return (
    <div
      ref={scrollRef}
      data-testid="narrative-view"
      onScroll={handleScroll}
      className="flex-1 overflow-y-auto p-4 space-y-4"
    >
      {segments.map((seg, i) => {
        switch (seg.kind) {
          case "text":
            return (
              <div
                key={i}
                className="prose prose-invert max-w-none"
                dangerouslySetInnerHTML={{ __html: seg.html! }}
              />
            );
          case "image":
            return (
              <figure key={i} className="my-4">
                <img
                  src={seg.url}
                  alt={seg.alt ?? ""}
                  className="rounded-lg max-w-full"
                />
                {seg.caption && (
                  <figcaption className="text-sm text-muted-foreground mt-1">
                    {seg.caption}
                  </figcaption>
                )}
              </figure>
            );
          case "separator":
            return (
              <hr
                key={i}
                data-testid="segment-separator"
                className="border-border my-4"
              />
            );
          case "system":
            return (
              <div
                key={i}
                data-testid="system-message"
                className="text-sm text-muted-foreground italic py-1"
              >
                {seg.text}
              </div>
            );
          case "turn-status":
            return (
              <div
                key={i}
                data-testid="turn-status"
                className="text-sm font-semibold text-accent-foreground py-1"
              >
                {seg.text}
              </div>
            );
          case "error":
            return (
              <div
                key={i}
                role="alert"
                className="text-sm text-destructive bg-destructive/10 rounded p-2"
              >
                {seg.text}
              </div>
            );
        }
      })}
    </div>
  );
}
