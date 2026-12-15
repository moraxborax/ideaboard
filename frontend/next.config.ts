import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

function readRootEnv(): Record<string, string> {
  const envPath = path.resolve(process.cwd(), "..", ".env");
  if (!fs.existsSync(envPath)) return {};
  const result: Record<string, string> = {};
  for (const line of fs.readFileSync(envPath, "utf8").split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const eq = trimmed.indexOf("=");
    if (eq === -1) continue;
    const key = trimmed.slice(0, eq).trim();
    const val = trimmed.slice(eq + 1).trim();
    result[key] = val;
  }
  return result;
}

const rootEnv = readRootEnv();
const backendUrl =
  process.env.BACKEND_INTERNAL_URL || rootEnv.BACKEND_INTERNAL_URL || "http://localhost:8000";
const allowedDevOrigins = (
  process.env.ALLOWED_DEV_ORIGINS ||
  rootEnv.ALLOWED_DEV_ORIGINS ||
  "localhost,127.0.0.1"
)
  .split(",")
  .map((s) => s.trim())
  .filter(Boolean);

const nextConfig: NextConfig = {
  output: "standalone",
  allowedDevOrigins,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
