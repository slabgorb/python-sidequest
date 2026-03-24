import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import { ConnectScreen } from "@/screens/ConnectScreen";

const GENRES = ["low_fantasy", "road_warrior", "elemental_harmony"];

describe("ConnectScreen", () => {
  // -- rendering -------------------------------------------------------------
  it("renders a player name input", () => {
    render(<ConnectScreen onConnect={vi.fn()} genres={GENRES} />);
    expect(screen.getByLabelText(/player name/i)).toBeInTheDocument();
  });

  it("renders a genre select", () => {
    render(<ConnectScreen onConnect={vi.fn()} genres={GENRES} />);
    expect(screen.getByLabelText(/genre/i)).toBeInTheDocument();
  });

  // -- validation ------------------------------------------------------------
  it("disables submit when fields are empty", () => {
    render(<ConnectScreen onConnect={vi.fn()} genres={GENRES} />);
    expect(screen.getByRole("button", { name: /connect/i })).toBeDisabled();
  });

  // -- submit ----------------------------------------------------------------
  it("calls onConnect with player name and genre on submit", async () => {
    const user = userEvent.setup();
    const onConnect = vi.fn();

    render(<ConnectScreen onConnect={onConnect} genres={GENRES} />);

    await user.type(screen.getByLabelText(/player name/i), "Aberu");
    // Select genre — interact via the combo/select role
    await user.selectOptions(screen.getByLabelText(/genre/i), "low_fantasy");
    await user.click(screen.getByRole("button", { name: /connect/i }));

    expect(onConnect).toHaveBeenCalledWith("Aberu", "low_fantasy");
  });

  // -- loading state ---------------------------------------------------------
  it("shows a loading spinner during connection", () => {
    render(
      <ConnectScreen
        onConnect={vi.fn()}
        genres={GENRES}
        isConnecting={true}
      />,
    );

    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  // -- error state -----------------------------------------------------------
  it("shows an error message on connection failure", () => {
    render(
      <ConnectScreen
        onConnect={vi.fn()}
        genres={GENRES}
        error="Connection refused"
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(/connection refused/i);
  });
});
