"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { DEMO_EMAILS, DEMO_PASSWORD, type DemoPersona } from "@/lib/api/demo";

const CHOICES: { persona: DemoPersona; title: string; detail: string }[] = [
  {
    persona: "coach",
    title: "Entrar como entrenador",
    detail: "Partido en vivo, estadísticas, convocatoria, puntos y entrenos.",
  },
  {
    persona: "player",
    title: "Entrar como jugador",
    detail: "La liga Fantasy del equipo: tu plantilla, el mercado y la clasificación.",
  },
];

/** En la demo pública no hay contraseñas: se entra con un toque como entrenador o como jugador. */
export function DemoLogin({ onLogin }: { onLogin: (email: string, password: string) => Promise<void> }) {
  const [busy, setBusy] = useState<DemoPersona | null>(null);

  async function enter(persona: DemoPersona) {
    setBusy(persona);
    try {
      await onLogin(DEMO_EMAILS[persona], DEMO_PASSWORD);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex flex-col gap-3">
      {CHOICES.map(({ persona, title, detail }) => (
        <Button
          key={persona}
          type="button"
          variant={persona === "coach" ? "cta" : "outline"}
          size="lg"
          className="h-auto flex-col items-start gap-1 rounded-2xl px-5 py-4 text-left whitespace-normal"
          disabled={busy !== null}
          onClick={() => void enter(persona)}
        >
          <span className="text-base font-bold">{busy === persona ? "Entrando…" : title}</span>
          <span className="text-sm font-normal opacity-85">{detail}</span>
        </Button>
      ))}
    </div>
  );
}
