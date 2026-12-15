/** @type {import('next').NextConfig} */
// When deployed as a single container, the browser talks only to Next.js and
// /api/* is proxied to the FastAPI backend running on the same machine.
const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";

const nextConfig = {
  output: "standalone",
  experimental: {
    // Claude thesis/report calls can take well over the 30s default.
    proxyTimeout: 180_000,
  },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` },
      { source: "/healthz", destination: `${BACKEND_URL}/health` },
    ];
  },
};
module.exports = nextConfig;
