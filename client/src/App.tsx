import { ConnectScreen } from "@/screens/ConnectScreen";

const GENRES = ["low_fantasy", "road_warrior", "elemental_harmony"];

function App() {
  return (
    <div data-testid="app" className="min-h-screen bg-background text-foreground">
      <header className="border-b px-4 py-3">
        <h1 className="text-xl font-bold">Sidequest</h1>
      </header>
      <main>
        <ConnectScreen onConnect={() => {}} genres={GENRES} />
      </main>
    </div>
  );
}

export default App;
