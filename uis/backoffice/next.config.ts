
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.BRASALAND_NEXT_DIST_DIR || ".next",

  experimental: {
    agentFeedback: true,
  },

  cacheComponents: true,
  partialPrefetching: true,

  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
