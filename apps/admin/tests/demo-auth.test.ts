import { describe, expect, it, vi } from "vitest";
import { DemoAuthProvider } from "@/lib/auth/demo";
import { signIn } from "@/lib/auth/flow";
import { loadConfig } from "@/lib/config";

const cfg = loadConfig({
  ADMIN_ENV: "local",
  ADMIN_DEMO: "1",
  CORE_API_URL: "http://core.test",
});

function response(status: number, body: unknown) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

describe("local demo admin auth", () => {
  it("is only enabled outside a production build", () => {
    expect(cfg.demo).toBe(true);
    expect(loadConfig({ ADMIN_DEMO: "1" }).demo).toBe(true);
    expect(
      loadConfig({ ADMIN_DEMO: "1", ADMIN_ENV: "staging", NODE_ENV: "production" }).demo,
    ).toBe(false);
  });

  it("signs in with the demo admin and returns an opsadmin account", async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(response(200, { token: "demo-secret" }))
      .mockResolvedValueOnce(
        response(200, {
          id: "u_admin_demo",
          name: "Demo Operations",
          email: "admin@demo.home-school.test",
          roles: ["opsadmin"],
        }),
      );
    const auth = new DemoAuthProvider(cfg, fetchImpl);
    const r = await signIn(auth, "admin@demo.home-school.test", "demo-admin");
    expect(r.status).toBe("ok");
    if (r.status !== "ok") throw new Error();
    expect(r.secret).toBe("demo-secret");
    expect(r.admin.roles).toEqual(["opsadmin"]);
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://core.test/v1/demo/auth/admin",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("returns a generic error for wrong credentials", async () => {
    const auth = new DemoAuthProvider(cfg, vi.fn().mockResolvedValue(response(401, {})));
    expect(await signIn(auth, "admin@demo.home-school.test", "wrong")).toEqual({
      status: "error",
      message: "Email or password is incorrect.",
    });
  });

  it("refuses a non-admin demo account", async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(response(200, { token: "t" }))
      .mockResolvedValueOnce(
        response(200, { id: "u_parent_demo", name: "Parent", roles: ["parent"] }),
      );
    const auth = new DemoAuthProvider(cfg, fetchImpl);
    const r = await signIn(auth, "parent@demo.home-school.test", "x");
    expect(r.status).toBe("error");
  });

  it("clears the demo session on logout", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(response(200, { ok: true }));
    const auth = new DemoAuthProvider(cfg, fetchImpl);
    await auth.deleteSession("t");
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://core.test/v1/demo/auth/logout",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
