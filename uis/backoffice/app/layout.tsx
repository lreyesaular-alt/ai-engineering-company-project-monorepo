import type { Metadata } from "next";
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
        <TelemetryProvider />

        <BackofficeShell>
          {children}
        </BackofficeShell>
      </body>
    </html>
  );
}