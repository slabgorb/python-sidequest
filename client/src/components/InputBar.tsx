import { useState, useCallback, type KeyboardEvent } from "react";
import { Input } from "@/components/ui/input";
import { Toggle } from "@/components/ui/toggle";

export interface InputBarProps {
  onSend: (text: string, aside: boolean) => void;
  disabled?: boolean;
  mobile?: boolean;
  thinking?: boolean;
  recording?: boolean;
}

export default function InputBar({ onSend, disabled, mobile, thinking, recording }: InputBarProps) {
  const [text, setText] = useState("");
  const [aside, setAside] = useState(false);

  const submit = useCallback(() => {
    const trimmed = text.trim();
    if (!trimmed) return;
    onSend(trimmed, aside);
    setText("");
  }, [text, aside, onSend]);

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLInputElement>) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        submit();
      }
    },
    [submit],
  );

  return (
    <div data-testid="input-bar" className="flex items-center gap-2">
      <div
        data-testid="ptt-indicator"
        className={`ptt-indicator ${recording ? "recording" : ""}`}
      />
      <Input
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        placeholder={thinking ? "The narrator is thinking..." : "What do you do?"}
        {...(mobile ? { "data-mobile": "true" } : {})}
      />
      <Toggle
        aria-label="Aside"
        pressed={aside}
        onPressedChange={(pressed) => setAside(pressed)}
        variant="outline"
      >
        Aside
      </Toggle>
    </div>
  );
}
