/**
 * Modo demo (`NEXT_PUBLIC_DEMO=1`): la app funciona sin servidor con un equipo ficticio.
 *
 * Las lecturas salen de una instantánea grabada contra la API real (`demo-snapshot.json`, ver
 * `scripts/record_demo_snapshot.py`). Sus fechas se desplazan semanas enteras hasta hoy, para que
 * el próximo partido siga siendo «próximo» y las semanas empiecen en lunes. Las escrituras no se
 * guardan: el partido en vivo se acepta (vive en el iPad) y el resto responde con un aviso.
 */

export const DEMO = process.env.NEXT_PUBLIC_DEMO === "1";

export const DEMO_READ_ONLY_MESSAGE = "Es una demo: los cambios no se guardan";

interface Snapshot {
  captured_on: string;
  responses: Record<string, unknown>;
}

interface DemoResult {
  status: number;
  envelope: { success: boolean; data: unknown; error: { code: string; message: string } | null };
}

const DAY_MS = 86_400_000;
const WEEK_DAYS = 7;
const DATE = /\b(\d{4})-(\d{2})-(\d{2})(?=T|\b)/g;

let snapshot: Promise<Snapshot> | null = null;

function loadSnapshot(): Promise<Snapshot> {
  snapshot ??= import("./demo-snapshot.json").then((module) => module.default as Snapshot);
  return snapshot;
}

/** Días (múltiplo de 7) que hay que sumar a las fechas grabadas para que hoy sea el día de la grabación. */
export function weekShift(capturedOn: string, today: Date): number {
  const captured = Date.UTC(...ymd(capturedOn));
  const now = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((now - captured) / DAY_MS / WEEK_DAYS) * WEEK_DAYS;
}

function ymd(date: string): [number, number, number] {
  const [y, m, d] = date.split("-").map(Number);
  return [y, m - 1, d];
}

/** Desplaza todas las fechas AAAA-MM-DD del texto (también las de fechas con hora). */
export function shiftDates(text: string, days: number): string {
  if (days === 0) return text;
  return text.replace(DATE, (_match, y: string, m: string, d: string) => {
    const shifted = new Date(Date.UTC(Number(y), Number(m) - 1, Number(d)) + days * DAY_MS);
    return shifted.toISOString().slice(0, 10);
  });
}

function ok(data: unknown): DemoResult {
  return { status: 200, envelope: { success: true, data, error: null } };
}

function refused(): DemoResult {
  return {
    status: 403,
    envelope: { success: false, data: null, error: { code: "demo", message: DEMO_READ_ONLY_MESSAGE } },
  };
}

function lookup(responses: Record<string, unknown>, key: string): unknown {
  if (key in responses) return responses[key];
  // Otra semana u otro filtro: lo grabado para la misma ruta, si lo hay.
  const path = key.split("?")[0];
  const similar = Object.keys(responses).find((k) => k.split("?")[0] === path);
  return similar === undefined ? undefined : responses[similar];
}

interface SyncBody {
  events?: { id: string }[];
  lineup_events?: { id: string }[];
  ratings?: { id: string }[];
}

export async function demoRequest(path: string, method: string, body: unknown): Promise<DemoResult> {
  const { captured_on: capturedOn, responses } = await loadSnapshot();
  const days = weekShift(capturedOn, new Date());

  if (method === "GET" || path === "/auth/login" || path === "/auth/refresh") {
    const key = `${method} ${shiftDates(path, -days)}`;
    const data = lookup(responses, key);
    if (data === undefined) {
      return { status: 404, envelope: { success: false, data: null, error: { code: "demo", message: "Sin datos en la demo" } } };
    }
    return ok(JSON.parse(shiftDates(JSON.stringify(data), days)));
  }
  if (path === "/auth/logout") return ok(null);
  if (method === "POST" && /^\/matches\/[^/]+\/sync$/.test(path)) {
    const sync = (body ?? {}) as SyncBody;
    const ids = [...(sync.events ?? []), ...(sync.lineup_events ?? []), ...(sync.ratings ?? [])].map((i) => i.id);
    return ok({ accepted: ids, duplicates: [], rejected: [] });
  }
  return refused();
}
