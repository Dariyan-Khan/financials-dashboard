import { createHash, timingSafeEqual } from "node:crypto";
import { NextResponse, type NextRequest } from "next/server";

const digest = (text: string) => createHash("sha256").update(text).digest();

/** Asks for a password on every page and API call when DASHBOARD_PASSWORD is set. */
export async function proxy(request: NextRequest) {
  const password = process.env.DASHBOARD_PASSWORD;
  if (!password) return NextResponse.next();

  const [scheme, encoded] = (request.headers.get("authorization") ?? "").split(" ");
  if (scheme?.toLowerCase() === "basic" && encoded) {
    const login = Buffer.from(encoded, "base64").toString("utf8");
    // Any user name will do: only the password counts.
    if (timingSafeEqual(digest(login.slice(login.indexOf(":") + 1)), digest(password))) {
      return NextResponse.next();
    }
    await new Promise((resolve) => setTimeout(resolve, 1000)); // slow down guessing
  }
  return new NextResponse("Password needed", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="Markets dashboard", charset="UTF-8"' },
  });
}
