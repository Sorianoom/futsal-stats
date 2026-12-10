import type { Metadata, Viewport } from "next";
import { Manrope } from "next/font/google";

import { AuthProvider } from "@/components/auth-provider";
import { DemoBanner } from "@/components/demo-banner";
import { PwaSetup } from "@/components/pwa-setup";

import "./globals.css";

const manrope = Manrope({
  variable: "--font-manrope",
  subsets: ["latin"],
});

// Subruta de la demo estática (GitHub Pages); vacía en la app normal.
const BASE = process.env.NEXT_PUBLIC_DEMO === "1" ? (process.env.DEMO_BASE_PATH ?? "") : "";

export const metadata: Metadata = {
  title: "Futsal Stats",
  description: "Estadísticas del equipo y su Fantasy: abre tus sobres, ficha, elige capitán y compite cada jornada.",
  // La imagen es src/app/opengraph-image.png; en Vercel, Next completa la URL absoluta con el dominio de producción.
  openGraph: {
    title: "Futsal Stats · El Fantasy del equipo",
    description: "Abre tus sobres, ficha, elige capitán y compite cada jornada.",
    siteName: "Futsal Stats",
    locale: "es_ES",
    type: "website",
  },
  twitter: { card: "summary_large_image" },
  manifest: `${BASE}/manifest.webmanifest`,
  icons: {
    // El SVG, para los navegadores modernos. El .ico (16, 32 y 48 px) lo enlaza Next por convención.
    icon: { url: `${BASE}/icon.svg`, type: "image/svg+xml" },
    apple: `${BASE}/icons/apple-touch-icon.png`,
  },
  appleWebApp: { capable: true, title: "Futsal Stats", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#1d4ed8",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="es"
      className={`${manrope.variable} h-full antialiased`}
    >
      <body className="min-h-full">
        <PwaSetup />
        <DemoBanner />
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
