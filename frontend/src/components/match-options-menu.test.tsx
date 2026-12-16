import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { MatchOptionsMenu } from "./match-options-menu";

function renderMenu() {
  const convocatoria = vi.fn();
  const borrar = vi.fn();
  render(
    <div>
      <p>Fuera del menú</p>
      <MatchOptionsMenu
        options={[
          { label: "Convocatoria", onSelect: convocatoria },
          { label: "Borrar estadísticas", onSelect: borrar, destructive: true },
        ]}
      />
    </div>,
  );
  return { convocatoria, borrar, toggle: screen.getByRole("button", { name: "Opciones del partido" }) };
}

describe("MatchOptionsMenu", () => {
  it("empieza cerrado y se abre con el botón ⋯", async () => {
    const { toggle } = renderMenu();

    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("button", { name: "Convocatoria" })).not.toBeInTheDocument();

    await userEvent.click(toggle);

    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "Convocatoria" })).toBeInTheDocument();
  });

  it("elegir una opción la ejecuta y cierra el menú", async () => {
    const { toggle, convocatoria, borrar } = renderMenu();

    await userEvent.click(toggle);
    await userEvent.click(screen.getByRole("button", { name: "Convocatoria" }));

    expect(convocatoria).toHaveBeenCalledTimes(1);
    expect(borrar).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Convocatoria" })).not.toBeInTheDocument();
  });

  it("marca en rojo las opciones destructivas", async () => {
    const { toggle } = renderMenu();

    await userEvent.click(toggle);

    expect(screen.getByRole("button", { name: "Borrar estadísticas" })).toHaveClass("text-destructive");
    expect(screen.getByRole("button", { name: "Convocatoria" })).not.toHaveClass("text-destructive");
  });

  it("se cierra con Escape", async () => {
    const { toggle } = renderMenu();

    await userEvent.click(toggle);
    await userEvent.keyboard("{Escape}");

    expect(toggle).toHaveAttribute("aria-expanded", "false");
  });

  it("se cierra al tocar fuera, pero no al tocar dentro", async () => {
    const { toggle } = renderMenu();

    await userEvent.click(toggle);
    fireEvent.pointerDown(screen.getByRole("button", { name: "Convocatoria" }));
    expect(toggle).toHaveAttribute("aria-expanded", "true");

    fireEvent.pointerDown(screen.getByText("Fuera del menú"));
    expect(toggle).toHaveAttribute("aria-expanded", "false");
  });

  it("el botón ⋯ también lo cierra", async () => {
    const { toggle } = renderMenu();

    await userEvent.click(toggle);
    await userEvent.click(toggle);

    expect(toggle).toHaveAttribute("aria-expanded", "false");
  });
});
