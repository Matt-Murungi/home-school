import "server-only";
import type { AdminConfig } from "../config";
import type { AccountState, AuthProvider } from "./types";

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

/**
 * Local connected-demo auth: the dashboard signs in with the seeded fictional admin account
 * against the demo core service. Production keeps Appwrite email + MFA (`AppwriteAuthProvider`);
 * this adapter is selected only by `ADMIN_DEMO=1` and never has MFA to bypass.
 */
export class DemoAuthProvider implements AuthProvider {
  readonly passwordOnly = true;
  private readonly base: string;

  constructor(
    cfg: AdminConfig,
    private readonly fetchImpl: FetchLike = (input, init) => fetch(input, init),
  ) {
    this.base = cfg.coreApiUrl.replace(/\/$/, "");
  }

  private async call(path: string, init: RequestInit = {}): Promise<Response> {
    if (!this.base) throw new Error("CORE_API_URL is required for the demo dashboard");
    return this.fetchImpl(`${this.base}${path}`, {
      ...init,
      headers: { "content-type": "application/json", ...(init.headers ?? {}) },
      cache: "no-store",
    });
  }

  async createPasswordSession(email: string, password: string) {
    const res = await this.call("/v1/demo/auth/admin", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    if (res.status === 401 || res.status === 403) return null;
    if (!res.ok) throw new Error("Demo sign-in unavailable");
    const body = (await res.json()) as { token?: string };
    return body.token ?? null;
  }

  async accountState(secret: string): Promise<AccountState> {
    const res = await this.call("/v1/demo/auth/me", {
      headers: { authorization: `Bearer ${secret}` },
    });
    if (res.status === 401) return { status: "invalid" };
    if (!res.ok) throw new Error("Demo session unavailable");
    const me = (await res.json()) as {
      id: string;
      name?: string;
      email?: string;
      roles?: string[];
    };
    return {
      status: "ok",
      account: {
        id: me.id,
        name: me.name ?? me.id,
        email: me.email ?? "",
        labels: me.roles ?? [],
        mfaEnrolled: true,
      },
    };
  }

  async startMfa(): Promise<{ challengeId: string }> {
    throw new Error("The demo account does not use MFA");
  }

  async completeMfa(): Promise<boolean> {
    return false;
  }

  async deleteSession(secret: string) {
    await this.call("/v1/demo/auth/logout", {
      method: "POST",
      headers: { authorization: `Bearer ${secret}` },
    });
  }
}
