import { renderHook } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { createElement, type ReactNode } from "react";
import { useGenreTheme } from "@/hooks/useGenreTheme";
import { ThemeProvider, useTheme } from "@/providers/ThemeProvider";
import { MessageType, type GameMessage } from "@/types/protocol";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Wrapper that renders hooks inside a ThemeProvider. */
function wrapper({ children }: { children: ReactNode }) {
  return createElement(ThemeProvider, null, children);
}

/** Spy on setTheme calls by rendering useTheme alongside useGenreTheme. */
function renderWithThemeSpy(messages: GameMessage[]) {
  const setThemeSpy = vi.fn();

  const { result, rerender } = renderHook(
    ({ msgs }: { msgs: GameMessage[] }) => {
      const themeCtx = useTheme();

      // Patch setTheme to spy on calls while still forwarding
      const originalSetTheme = themeCtx.setTheme;
      const patchedSetTheme = (...args: Parameters<typeof originalSetTheme>) => {
        setThemeSpy(...args);
        return originalSetTheme(...args);
      };

      // Monkey-patch for observation — useGenreTheme should call setTheme from context
      vi.spyOn(themeCtx, "setTheme").mockImplementation(patchedSetTheme);

      useGenreTheme(msgs);
      return themeCtx;
    },
    { wrapper, initialProps: { msgs: messages } },
  );

  return { result, rerender, setThemeSpy };
}

// ---------------------------------------------------------------------------
// Fixtures
// ---------------------------------------------------------------------------

function makeSessionEvent(
  event: string,
  genre?: Record<string, unknown>,
): GameMessage {
  return {
    type: MessageType.SESSION_EVENT,
    payload: { event, ...(genre !== undefined ? { genre } : {}) },
    player_id: "server",
  };
}

const LOW_FANTASY_GENRE = {
  name: "low_fantasy",
  theme: {
    colors: { "--primary": "210 40% 30%" },
    fontFamily: "Cinzel",
  },
};

const ROAD_WARRIOR_GENRE = {
  name: "road_warrior",
  theme: {
    colors: { "--primary": "30 80% 50%" },
    fontFamily: "Rajdhani",
  },
};

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("useGenreTheme", () => {
  it("does nothing when messages array is empty", () => {
    const { setThemeSpy } = renderWithThemeSpy([]);
    expect(setThemeSpy).not.toHaveBeenCalled();
  });

  it("extracts genre theme from SESSION_EVENT join payload and calls setTheme", () => {
    const joinMsg = makeSessionEvent("join", LOW_FANTASY_GENRE);
    const { setThemeSpy } = renderWithThemeSpy([joinMsg]);

    expect(setThemeSpy).toHaveBeenCalledWith({
      name: "low_fantasy",
      colors: { "--primary": "210 40% 30%" },
      fontFamily: "Cinzel",
    });
  });

  it("ignores SESSION_EVENT with non-join events (e.g., leave)", () => {
    const leaveMsg = makeSessionEvent("leave", LOW_FANTASY_GENRE);
    const { setThemeSpy } = renderWithThemeSpy([leaveMsg]);

    expect(setThemeSpy).not.toHaveBeenCalled();
  });

  it("ignores non-SESSION_EVENT messages (e.g., NARRATION)", () => {
    const narration: GameMessage = {
      type: MessageType.NARRATION,
      payload: { text: "The wind howls." },
      player_id: "server",
    };
    const { setThemeSpy } = renderWithThemeSpy([narration]);

    expect(setThemeSpy).not.toHaveBeenCalled();
  });

  it("handles SESSION_EVENT with missing genre/theme data gracefully", () => {
    // join event but no genre data at all
    const noGenre = makeSessionEvent("join");
    const { setThemeSpy } = renderWithThemeSpy([noGenre]);

    // Should not crash and should not call setTheme
    expect(setThemeSpy).not.toHaveBeenCalled();
  });

  it("updates theme when a new SESSION_EVENT join arrives (genre switch)", () => {
    const firstJoin = makeSessionEvent("join", LOW_FANTASY_GENRE);
    const { setThemeSpy, rerender } = renderWithThemeSpy([firstJoin]);

    // First theme set
    expect(setThemeSpy).toHaveBeenCalledWith(
      expect.objectContaining({ name: "low_fantasy" }),
    );

    // Genre switch mid-session
    const secondJoin = makeSessionEvent("join", ROAD_WARRIOR_GENRE);
    rerender({ msgs: [firstJoin, secondJoin] });

    expect(setThemeSpy).toHaveBeenCalledWith(
      expect.objectContaining({ name: "road_warrior" }),
    );
  });
});
