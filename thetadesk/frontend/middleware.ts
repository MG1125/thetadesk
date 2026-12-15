import { NextRequest, NextResponse } from "next/server";

// Optional password gate for the hosted app. If APP_PASSWORD is unset (local
// dev), everything is open. Any username works; only the password is checked.
export function middleware(req: NextRequest) {
  const password = process.env.APP_PASSWORD;
  if (!password) return NextResponse.next();

  const header = req.headers.get("authorization") ?? "";
  if (header.startsWith("Basic ")) {
    try {
      const decoded = atob(header.slice(6));
      const supplied = decoded.slice(decoded.indexOf(":") + 1);
      if (supplied === password) return NextResponse.next();
    } catch {
      // fall through to 401
    }
  }
  return new NextResponse("Authentication required", {
    status: 401,
    headers: { "WWW-Authenticate": 'Basic realm="ThetaDesk"' },
  });
}

export const config = {
  // Health check stays public so the host can tell the app is up. App icons and
  // the web manifest are public too: iOS fetches them without credentials when
  // adding the app to the Home Screen.
  matcher: ["/((?!healthz|_next/static|_next/image|favicon.ico|icon.svg|apple-icon.png|manifest.webmanifest).*)"],
};
