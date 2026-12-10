"use client";

import { useEffect } from "react";

import { DEMO } from "@/lib/api/demo";
import { registerServiceWorker, requestPersistentStorage } from "@/pwa/register";

/** El service worker solo existe en el sitio construido: en desarrollo taparía los cambios. */
// La demo se sirve bajo una subruta y sin servidor: sin service worker.
const IS_PRODUCTION = process.env.NODE_ENV === "production" && !DEMO;

/** Activa lo necesario para usar la app instalada y sin red. No pinta nada. */
export function PwaSetup({ enabled = IS_PRODUCTION }: { enabled?: boolean }) {
  useEffect(() => {
    if (!enabled) return;
    void registerServiceWorker();
    void requestPersistentStorage();
  }, [enabled]);

  return null;
}
