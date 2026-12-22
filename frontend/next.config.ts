import type { NextConfig } from "next";

const api = process.env.API_URL ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  // The browser only ever talks to this app, so the API needs no CORS rules.
  rewrites: async () => [{ source: "/api/:path*", destination: `${api}/api/:path*` }],
  // The first load of the day downloads every series, which can take a while.
  experimental: { proxyTimeout: 180_000 },
};

export default config;
