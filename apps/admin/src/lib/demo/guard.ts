import "server-only";
import { canAccessPath } from "@/lib/roles";
import { currentAdmin } from "@/lib/session";
import { loadConfig } from "@/lib/config";

/** Route-handler guard: the demo operations actions need the same admin role as their page. */
export async function demoRouteAllowed(route: string): Promise<boolean> {
  if (!loadConfig().demo) return false;
  const admin = await currentAdmin();
  return !!admin && canAccessPath(route, admin.roles);
}

export function formString(form: FormData, key: string): string {
  const v = form.get(key);
  return typeof v === "string" ? v.trim() : "";
}
