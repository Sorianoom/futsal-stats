import { DEMO } from "@/lib/api/demo";

const REPO_URL = "https://github.com/Sorianoom/futsal-stats";

/** Aviso fijo de la demo pública: equipo ficticio y cambios que no se guardan. */
export function DemoBanner({ enabled = DEMO }: { enabled?: boolean }) {
  if (!enabled) return null;
  return (
    <div className="bg-amber-100 px-4 py-2 text-center text-sm text-amber-950">
      Demo con un equipo ficticio: puedes probarlo todo, pero los cambios no se guardan ·{" "}
      <a href={REPO_URL} className="font-semibold underline">
        Código en GitHub
      </a>
    </div>
  );
}
