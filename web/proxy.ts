import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

/**
 * Valikuline HTTP basic auth kogu saidile. Kui SITE_PASSWORD on seadistatud, nõutakse parooli
 * (kasutajanimi SITE_USER, vaikimisi "oigusinfo"). Kui SITE_PASSWORD puudub või on tühi, on sait avatud.
 */
function safeEqual(a: string, b: string): boolean {
  let diff = a.length ^ b.length;
  const n = Math.max(a.length, b.length);
  for (let i = 0; i < n; i++) diff |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return diff === 0;
}

function parseBasic(header: string | null): [string, string] | null {
  if (!header?.startsWith("Basic ")) return null;
  try {
    const bytes = Uint8Array.from(atob(header.slice(6).trim()), (c) => c.charCodeAt(0));
    const decoded = new TextDecoder().decode(bytes);
    const i = decoded.indexOf(":");
    return i < 0 ? null : [decoded.slice(0, i), decoded.slice(i + 1)];
  } catch {
    return null;
  }
}

export function proxy(request: NextRequest) {
  const password = process.env.SITE_PASSWORD;
  if (!password) return NextResponse.next();
  const user = process.env.SITE_USER || "oigusinfo";
  const cred = parseBasic(request.headers.get("authorization"));
  // mõlemad võrdlused tehakse alati, et ajast ei saaks kasutajanime kohta järeldada
  const okUser = safeEqual(cred?.[0] ?? "", user);
  const okPass = safeEqual(cred?.[1] ?? "", password);
  if (cred && okUser && okPass) return NextResponse.next();
  return new NextResponse("Autentimine on nõutav.", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="Oigusinfo", charset="UTF-8"' },
  });
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
