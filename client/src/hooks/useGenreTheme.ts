import { useEffect, useRef } from "react";
import { MessageType, type GameMessage } from "@/types/protocol";
import { useTheme, type GenreTheme } from "@/providers/ThemeProvider";

/**
 * Listens for SESSION_EVENT "join" messages and updates ThemeProvider
 * with the genre's theme (colors + fontFamily).
 */
export function useGenreTheme(messages: GameMessage[]): void {
  const { setTheme } = useTheme();
  const appliedRef = useRef<string | null>(null);

  useEffect(() => {
    // Find the last SESSION_EVENT join message with valid theme data
    const joinMessages = messages.filter(
      (m) => m.type === MessageType.SESSION_EVENT && m.payload.event === "join",
    );

    const lastJoin = joinMessages[joinMessages.length - 1];
    if (!lastJoin) return;

    const genre = lastJoin.payload.genre as
      | { name?: string; theme?: { colors?: Record<string, string>; fontFamily?: string } }
      | undefined;

    if (!genre?.theme || !genre.name) return;

    // Skip if we already applied this genre
    if (appliedRef.current === genre.name) return;

    const newTheme: GenreTheme = {
      name: genre.name,
      ...(genre.theme.colors && { colors: genre.theme.colors }),
      ...(genre.theme.fontFamily && { fontFamily: genre.theme.fontFamily }),
    };

    appliedRef.current = genre.name;
    setTheme(newTheme);
  }, [messages, setTheme]);
}
