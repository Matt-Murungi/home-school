import { NextResponse, type NextRequest } from "next/server";
import { isSameOriginPost } from "@/lib/access";
import { coreRequest, kampalaInputToUtc } from "@/lib/demo/core";
import { demoRouteAllowed, formString } from "@/lib/demo/guard";
import { requireAccess } from "@/lib/session";

function back(req: NextRequest, path: string, key: "ok" | "error", message: string) {
  const url = new URL(path, req.url);
  url.searchParams.set(key, message);
  return NextResponse.redirect(url, 303);
}

export async function POST(req: NextRequest) {
  await requireAccess("/api/demo/cover");
  if (!isSameOriginPost(req.headers)) {
    return new NextResponse("Cross-site request refused", { status: 403 });
  }
  if (!(await demoRouteAllowed("/sessions"))) {
    return back(req, "/sessions", "error", "Operations admin access is required.");
  }
  const form = await req.formData();
  const from = kampalaInputToUtc(formString(form, "cover_from"));
  const to = kampalaInputToUtc(formString(form, "cover_to"));
  if (!from || !to) {
    return back(req, "/sessions", "error", "Choose a valid cover window.");
  }
  const result = await coreRequest("/v1/demo/admin/sessions/" + encodeURIComponent(formString(form, "session_id")) + "/cover", {
    method: "POST",
    body: JSON.stringify({
      teacher_id: formString(form, "teacher_id"),
      reason: formString(form, "reason"),
      cover_from: from,
      cover_to: to,
    }),
  });
  if (!result.ok) return back(req, "/sessions", "error", result.message);
  return back(req, "/sessions", "ok", "Substitute assigned and handover generated.");
}
