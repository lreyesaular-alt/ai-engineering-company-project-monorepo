import type { Metadata } from "next";
import { Suspense } from "react";
import { Geist, Geist_Mono } from "next/font/google";
import BackofficeShell from "../components/BackofficeShell";
import TelemetryProvider from "./TelemetryProvider";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "BrasaLand | Backoffice",
  description: "Panel de administración de BrasaLand",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="es"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <Suspense fallback={null}>
          <TelemetryProvider />
        </Suspense>

        <Suspense
          fallback={
            <div className="min-h-screen flex items-center justify-center bg-zinc-100 text-zinc-700">
              Cargando BrasaLand...
            </div>
          }
        >
          <BackofficeShell>
            {children}
          </BackofficeShell>
        </Suspense>
      </body>
    </html>
  );
}