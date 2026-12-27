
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
];

const inventoryNavigation = [
  {
    label: "Productos",
    href: "/backoffice/inventory/products",
    icon: "📦",
  },
  {
    label: "Registrar entrada",
    href: "/backoffice/inventory/orders/inbound",
    icon: "📥",
  },
  {
    label: "Registrar salida",
    href: "/backoffice/inventory/orders/outbound",
    icon: "📤",
  },
  {
    label: "Historial",
    href: "/backoffice/inventory/orders",
    icon: "📜",
  },
];

const reportingNavigation = [
  {
    label: "Telemetría técnica",
    href: "/reporting/telemetry",
    icon: "📊",
  },
  {
    label: "Desempeño semanal",
    href: "/reporting",
    icon: "📈",
  },
];

const accountNavigation = [
  {
    label: "Mi perfil",
    href: "/account/profile",
    icon: "👤",
  },
];

type NavigationItem = {
  label: string;
  href: string;
  icon: string;
};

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

  function renderNavigationItem(item: NavigationItem) {
    const isActive =
      item.href === "/incidents"
        ? pathname === item.href ||
          pathname.startsWith(`${item.href}/`)
        : pathname === item.href;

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
  }

  if (isPublicPage) {
    return <>{children}</>;
  }

  return (
    <div className="min-h-screen bg-zinc-100 text-zinc-900 md:flex">
      <aside className="flex flex-col bg-zinc-900 p-5 text-white md:sticky md:top-0 md:h-screen md:w-64 md:shrink-0 md:overflow-y-auto">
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
          className="flex flex-col gap-5"
        >
          <div className="flex flex-col gap-2">
            {navigation.map(renderNavigationItem)}
          </div>

          <div className="border-t border-zinc-700 pt-5">
            <p className="mb-3 px-4 text-xs font-semibold uppercase tracking-widest text-zinc-400">
              Inventario
            </p>

            <div className="flex flex-col gap-2">
              {inventoryNavigation.map(renderNavigationItem)}
            </div>
          </div>

          <div className="border-t border-zinc-700 pt-5">
            <p className="mb-3 px-4 text-xs font-semibold uppercase tracking-widest text-zinc-400">
              Informes
            </p>

            <div className="flex flex-col gap-2">
              {reportingNavigation.map(renderNavigationItem)}
            </div>
          </div>

          <div className="border-t border-zinc-700 pt-5">
            <p className="mb-3 px-4 text-xs font-semibold uppercase tracking-widest text-zinc-400">
              Cuenta
            </p>

            <div className="flex flex-col gap-2">
              {accountNavigation.map(renderNavigationItem)}
            </div>
          </div>
        </nav>

        <div className="mt-auto pt-8">
          <div className="border-t border-zinc-700 pt-5">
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
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        {children}
      </div>
    </div>
  );
}
