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
  await requireAccess("/api/demo/follow-up");
  if (!isSameOriginPost(req.headers)) {
    return new NextResponse("Cross-site request refused", { status: 403 });
  }
  if (!(await demoRouteAllowed("/sessions"))) {
    return back(req, "/sessions", "error", "Operations admin access is required.");
  }
  const form = await req.formData();
  const start = kampalaInputToUtc(formString(form, "start"));
  if (!start) return back(req, "/sessions", "error", "Choose a valid lesson start.");
  const end = new Date(new Date(start).getTime() + 60 * 60 * 1000).toISOString();
  const result = await coreRequest("/v1/demo/admin/assignments", {
    method: "POST",
    body: JSON.stringify({
      child_id: formString(form, "child_id"),
      teacher_id: formString(form, "teacher_id"),
      start_at: start,
      end_at: end,
      reason: formString(form, "reason"),
    }),
  });
  if (!result.ok) return back(req, "/sessions", "error", result.message);
  return back(req, "/sessions", "ok", "Follow-up lesson scheduled. Assign cover if needed.");
}
