import { createContext, useContext, useState, useCallback, type ReactNode } from 'react';

export interface CharacterState {
  name: string;
  hp: number;
  max_hp: number;
  statuses: string[];
  inventory: string[];
}

export interface ClientGameState {
  characters: CharacterState[];
  location: string;
  quests: Record<string, string>;
}

export interface GameStateContextValue {
  state: ClientGameState;
  setState: (state: ClientGameState) => void;
}

export const EMPTY_GAME_STATE: ClientGameState = {
  characters: [],
  location: '',
  quests: {},
};

const GameStateContext = createContext<GameStateContextValue>({
  state: EMPTY_GAME_STATE,
  setState: () => {},
});

export interface GameStateProviderProps {
  children: ReactNode;
}

export function GameStateProvider({ children }: GameStateProviderProps) {
  const [state, setStateRaw] = useState<ClientGameState>(EMPTY_GAME_STATE);
  const setState = useCallback((s: ClientGameState) => setStateRaw(s), []);

  return (
    <GameStateContext.Provider value={{ state, setState }}>
      {children}
    </GameStateContext.Provider>
  );
}

export function useGameState(): GameStateContextValue {
  return useContext(GameStateContext);
}
