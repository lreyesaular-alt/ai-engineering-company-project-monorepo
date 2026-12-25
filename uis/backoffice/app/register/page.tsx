"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "../../lib/api";
import { setToken } from "../../lib/auth";

export default function RegisterPage() {
  const router = useRouter();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setError("");
    setLoading(true);

    try {
      await api("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
        }),
      });

      const loginResponse = await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
        }),
      });

      const data = await loginResponse.json();

      if (!data?.access_token) {
        throw new Error("La API no devolvió un token válido.");
      }

      setToken(data.access_token);
      router.push("/account/profile");
    } catch (err) {
      console.error("Error registrando usuario:", err);

      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("No se pudo completar el registro.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="flex min-h-screen w-full items-center justify-center bg-zinc-100 p-6 text-zinc-900">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-md space-y-5 rounded-2xl border border-zinc-200 bg-white p-8 shadow-lg"
      >
        <p className="text-lg font-bold text-orange-700">BrasaLand</p>
        <h1 className="text-2xl font-bold">Crear cuenta</h1>

        <div>
          <label htmlFor="email" className="mb-1 block">
            Correo electrónico
          </label>

          <input
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="w-full rounded-lg border border-zinc-300 bg-white p-3 text-zinc-900 focus:border-orange-600 focus:outline-none focus:ring-2 focus:ring-orange-200"
          />
        </div>

        <div>
          <label htmlFor="password" className="mb-1 block">
            Contraseña
          </label>

          <input
            id="password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="w-full rounded-lg border border-zinc-300 bg-white p-3 text-zinc-900 focus:border-orange-600 focus:outline-none focus:ring-2 focus:ring-orange-200"
          />
        </div>

        {error && (
          <p className="rounded-lg bg-red-50 p-3 text-sm text-red-800" role="alert">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-lg bg-orange-700 px-4 py-3 font-semibold text-white hover:bg-orange-800 disabled:opacity-50"
        >
          {loading ? "Creando cuenta..." : "Crear cuenta"}
        </button>

        <p className="text-center text-sm text-zinc-600">
          ¿Ya tienes cuenta?{" "}
          <Link href="/login" className="font-semibold text-orange-700 hover:underline">
            Inicia sesión
          </Link>
        </p>
      </form>
    </main>
  );
}
