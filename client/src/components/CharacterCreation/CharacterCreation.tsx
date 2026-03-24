import { useState } from "react";

export interface CreationScene {
  phase: string;
  scene_index: number;
  total_scenes: number;
  narration: string;
  choices: string[];
  input_type: string;
  character_preview: Record<string, unknown>;
}

export interface CharacterCreationProps {
  scene: CreationScene | null;
  loading: boolean;
  onRespond: (payload: Record<string, unknown>) => void;
}

export function CharacterCreation({ scene, loading, onRespond }: CharacterCreationProps) {
  const [inputValue, setInputValue] = useState("");

  if (loading) {
    return (
      <div data-testid="character-creation">
        <div data-testid="creation-loading" role="status">Loading...</div>
      </div>
    );
  }

  if (!scene) {
    return <div data-testid="character-creation" />;
  }

  const handleChoice = (index: number) => {
    onRespond({ action: "choice", index });
  };

  const handleFreeform = () => {
    onRespond({ action: "freeform", text: inputValue });
    setInputValue("");
  };

  const handleName = () => {
    onRespond({ action: "name", name: inputValue });
    setInputValue("");
  };

  const handleConfirm = () => {
    onRespond({ action: "confirm" });
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (scene.input_type === "freeform") handleFreeform();
    else if (scene.input_type === "name") handleName();
  };

  return (
    <div data-testid="character-creation" className="flex flex-col items-center p-6 gap-4">
      <p className="text-sm text-muted-foreground">
        Step {scene.scene_index + 1} of {scene.total_scenes}
      </p>

      <p className="text-lg">{scene.narration}</p>

      {scene.input_type === "choice" && scene.choices.length > 0 && (
        <div className="flex flex-col gap-2">
          {scene.choices.map((choice, i) => (
            <button key={i} onClick={() => handleChoice(i)} className="rounded-md border px-4 py-2">
              {choice}
            </button>
          ))}
        </div>
      )}

      {(scene.input_type === "freeform" || scene.input_type === "name") && (
        <form onSubmit={handleSubmit} className="flex gap-2 w-full max-w-md">
          <input
            type="text"
            role="textbox"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            className="flex-1 rounded-md border px-3 py-2"
          />
          <button type="submit">Submit</button>
        </form>
      )}

      {scene.input_type === "confirm" && (
        <button onClick={handleConfirm} className="rounded-md border px-4 py-2">
          Confirm
        </button>
      )}
    </div>
  );
}
