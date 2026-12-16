import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Player } from "@/lib/api/types";

import { MvpDialog } from "./mvp-dialog";

const setMatchMvp = vi.fn();
vi.mock("@/lib/api/matches", () => ({
  setMatchMvp: (...args: unknown[]) => setMatchMvp(...args),
}));

function player(id: string, name: string, dorsal: number): Player {
  return { id, name, dorsal, position: "field", status: "available", is_active: true, has_account: false };
}

const PLAYERS = [player("p1", "Ana Ruiz", 7), player("p2", "Bea Gil", 10)];

function renderDialog(overrides: Partial<Parameters<typeof MvpDialog>[0]> = {}) {
  const props = {
    open: true,
    matchId: "m1",
    players: PLAYERS,
    current: null,
    onSaved: vi.fn(),
    onClose: vi.fn(),
    ...overrides,
  };
  render(<MvpDialog {...props} />);
  return props;
}

describe("MvpDialog", () => {
  beforeEach(() => {
    setMatchMvp.mockReset();
  });

  it("guarda el jugador elegido como MVP", async () => {
    setMatchMvp.mockResolvedValue(undefined);
    const { onSaved } = renderDialog();

    const save = screen.getByRole("button", { name: "Guardar MVP" });
    expect(save).toBeDisabled();
    await userEvent.click(screen.getByRole("radio", { name: /Bea Gil/ }));
    await userEvent.click(save);

    expect(setMatchMvp).toHaveBeenCalledWith("m1", "p2");
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith("p2"));
  });

  it("no deja guardar el mismo MVP que ya tiene", () => {
    renderDialog({ current: "p1" });

    expect(screen.getByRole("radio", { name: /Ana Ruiz/ })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("button", { name: "Guardar MVP" })).toBeDisabled();
  });

  it("quitar MVP guarda null", async () => {
    setMatchMvp.mockResolvedValue(undefined);
    const { onSaved } = renderDialog({ current: "p1" });

    await userEvent.click(screen.getByRole("button", { name: "Quitar MVP" }));

    expect(setMatchMvp).toHaveBeenCalledWith("m1", null);
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(null));
  });

  it("sin MVP no ofrece quitarlo", () => {
    renderDialog();

    expect(screen.queryByRole("button", { name: "Quitar MVP" })).not.toBeInTheDocument();
  });

  it("si falla al guardar avisa y deja reintentar", async () => {
    setMatchMvp.mockRejectedValue(new Error("network"));
    const { onSaved } = renderDialog();

    await userEvent.click(screen.getByRole("radio", { name: /Ana Ruiz/ }));
    await userEvent.click(screen.getByRole("button", { name: "Guardar MVP" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo guardar");
    expect(onSaved).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Guardar MVP" })).toBeEnabled();
  });

  it("sin jugadores en el partido lo dice", () => {
    renderDialog({ players: [] });

    expect(screen.getByText("Aún no ha jugado nadie en este partido.")).toBeInTheDocument();
    expect(screen.queryByRole("radiogroup")).not.toBeInTheDocument();
  });

  it("cancelar cierra sin guardar", async () => {
    const { onClose } = renderDialog();

    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    expect(onClose).toHaveBeenCalledTimes(1);
    expect(setMatchMvp).not.toHaveBeenCalled();
  });
});
