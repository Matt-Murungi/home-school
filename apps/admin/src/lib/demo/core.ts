import "server-only";
import { cookies } from "next/headers";
import { SESSION_COOKIE } from "@/lib/access";
import { loadConfig } from "@/lib/config";

export type CoreResult<T> =
  | { ok: true; status: number; data: T }
  | { ok: false; status: number; code: string; message: string };

/** Server-side calls to the local demo core as the signed-in admin (the cookie holds its token). */
export async function coreRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<CoreResult<T>> {
  const cfg = loadConfig();
  const token = (await cookies()).get(SESSION_COOKIE)?.value ?? "";
  const base = cfg.coreApiUrl.replace(/\/$/, "");
  if (!cfg.demo || !base || !token) {
    return { ok: false, status: 503, code: "demo_unavailable", message: "Demo core is not configured" };
  }
  const res = await fetch(`${base}${path}`, {
    ...init,
    headers: {
      "content-type": "application/json",
      authorization: `Bearer ${token}`,
      ...(init.headers ?? {}),
    },
    cache: "no-store",
  });
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  if (!res.ok) {
    const err = (body as { error?: { code?: string; message?: string } } | null)?.error;
    return {
      ok: false,
      status: res.status,
      code: err?.code ?? "request_failed",
      message: err?.message ?? "The demo core refused the request",
    };
  }
  return { ok: true, status: res.status, data: body as T };
}

export function kampalaInputToUtc(value: string): string | null {
  // Africa/Kampala is UTC+3 all year (no DST). datetime-local has no offset.
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return null;
  const d = new Date(`${value}:00+03:00`);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

export function utcToKampalaInput(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Kampala",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).formatToParts(d);
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  return `${get("year")}-${get("month")}-${get("day")}T${get("hour")}:${get("minute")}`;
}

export function displayKampala(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return `${new Intl.DateTimeFormat("en-GB", {
    timeZone: "Africa/Kampala",
    weekday: "short",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(d)} (Kampala)`;
}

export function defaultStart(minutesAhead = 10): string {
  const d = new Date(Date.now() + minutesAhead * 60_000);
  return utcToKampalaInput(d.toISOString());
}
