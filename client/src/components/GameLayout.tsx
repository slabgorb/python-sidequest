import { useState, useEffect, useCallback } from "react";
import { NarrativeView } from "@/screens/NarrativeView";
import InputBar from "@/components/InputBar";
import { PartyPanel } from "@/components/PartyPanel";
import { AudioStatus } from "@/components/AudioStatus";
import { useBreakpoint } from "@/hooks/useBreakpoint";
import type { CharacterSummary } from "@/components/PartyPanel";
import type { GameMessage } from "@/types/protocol";

export interface GameLayoutProps {
  messages: GameMessage[];
  characters: CharacterSummary[];
  onSend: (text: string, aside: boolean) => void;
  disabled: boolean;
}

export function GameLayout({ messages, characters, onSend, disabled }: GameLayoutProps) {
  const breakpoint = useBreakpoint();
  const isMobile = breakpoint === "mobile";
  const isTablet = breakpoint === "tablet";

  const [overlayOpen, setOverlayOpen] = useState(false);

  // P key and Escape handlers for mobile overlay
  useEffect(() => {
    if (!isMobile) return;

    const handler = (e: KeyboardEvent) => {
      // Escape closes overlay
      if (e.key === "Escape") {
        setOverlayOpen(false);
        return;
      }

      // P toggles overlay (skip when in input fields)
      if (e.key === "p") {
        const tag = (e.target as HTMLElement)?.tagName?.toLowerCase();
        if (tag === "input" || tag === "textarea" || tag === "select") return;
        if ((e.target as HTMLElement)?.isContentEditable) return;
        e.stopImmediatePropagation(); // prevent PartyPanel's own handler
        setOverlayOpen((prev) => !prev);
      }
    };
    // Use capture phase to fire before PartyPanel's handler
    document.addEventListener("keydown", handler, true);
    return () => document.removeEventListener("keydown", handler, true);
  }, [isMobile]);

  // Close overlay when leaving mobile breakpoint
  useEffect(() => {
    if (!isMobile) {
      setOverlayOpen(false);
    }
  }, [isMobile]);

  // No-op toggle for non-mobile (PartyPanel requires onToggle prop)
  const noopToggle = useCallback(() => {}, []);

  return (
    <div
      data-testid="game-layout"
      data-breakpoint={breakpoint}
      className="flex flex-col flex-1 min-h-0"
    >
      <div className="flex flex-1 min-h-0">
        {/* Sidebar — visible on desktop (expanded) and tablet (collapsed) */}
        {!isMobile && (
          <PartyPanel
            characters={characters}
            collapsed={isTablet}
            onToggle={noopToggle}
          />
        )}

        {/* Main content area */}
        <div className="flex flex-col flex-1 min-h-0">
          <NarrativeView messages={messages} />
          <div className="border-t border-border/50 px-4 py-4 mb-2 bg-card/50">
            <InputBar onSend={onSend} disabled={disabled} mobile={isMobile} />
          </div>
        </div>
      </div>

      {/* AudioStatus — always visible */}
      <AudioStatus
        nowPlaying={null}
        volumes={{ music: 50, sfx: 50, voice: 50 }}
        muted={{ music: false, sfx: false, voice: false }}
        onVolumeChange={() => {}}
        onMuteToggle={() => {}}
      />

      {/* Mobile: PartyPanel as overlay (visible) or hidden (not visible) */}
      {isMobile && (
        overlayOpen ? (
          <div
            data-testid="party-overlay"
            className="fixed inset-0 bg-black/50 z-40 flex items-center justify-center"
            onClick={() => setOverlayOpen(false)}
          >
            <div
              className="bg-background w-full h-full overflow-auto"
              onClick={(e) => e.stopPropagation()}
            >
              <PartyPanel
                characters={characters}
                collapsed={false}
                onToggle={() => setOverlayOpen(false)}
              />
            </div>
          </div>
        ) : (
          <div style={{ display: "none" }} aria-hidden="true">
            <PartyPanel
              characters={characters}
              collapsed={false}
              onToggle={noopToggle}
            />
          </div>
        )
      )}
    </div>
  );
}
