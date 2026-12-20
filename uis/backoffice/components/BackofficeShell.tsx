
"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { clearToken } from "../lib/auth";

const navigation = [
  {
    label: "Dashboard",
    href: "/",
    icon: "📊",
  },
  {
    label: "Incidentes",
    href: "/incidents",
    icon: "📋",
  },
  {
    label: "Mi perfil",
    href: "/account/profile",
    icon: "👤",
  },
];

export default function BackofficeShell({
  children,
}: {
  children: ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();

  const isPublicPage =
    pathname === "/login" || pathname === "/register";

  function handleLogout() {
    clearToken();
    router.replace("/login");
  }

  if (isPublicPage) {
    return <>{children}</>;
  }

  return (
    <div className="min-h-screen bg-zinc-100 text-zinc-900 md:flex">
      <aside className="flex flex-col bg-zinc-900 p-5 text-white md:sticky md:top-0 md:h-screen md:w-64 md:shrink-0">
        <div className="mb-8">
          <Link
            href="/"
            className="text-xl font-bold tracking-wide text-white"
          >
            🔥 BRASALAND
          </Link>

          <p className="mt-2 text-xs uppercase tracking-widest text-zinc-400">
            Backoffice
          </p>
        </div>

        <nav
          aria-label="Menú principal"
          className="flex flex-wrap gap-2 md:flex-col"
        >
          {navigation.map((item) => {
            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname === item.href ||
                  pathname.startsWith(`${item.href}/`);

            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                className={`flex items-center gap-3 rounded-lg px-4 py-3 text-sm font-medium transition ${
                  isActive
                    ? "bg-orange-600 text-white"
                    : "text-zinc-300 hover:bg-zinc-800 hover:text-white"
                }`}
              >
                <span aria-hidden="true">{item.icon}</span>
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="mt-6 border-t border-zinc-700 pt-5 md:mt-auto">
          <button
            type="button"
            onClick={handleLogout}
            className="w-full rounded-lg border border-zinc-600 px-4 py-3 text-left text-sm font-medium text-zinc-300 transition hover:bg-zinc-800 hover:text-white"
          >
            🚪 Cerrar sesión
          </button>

          <p className="mt-5 text-xs text-zinc-500">
            BrasaLand · Administración
          </p>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        {children}
      </div>
    </div>
  );
}
