import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ command, mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), "VITE_"), ...process.env };
  if (command === "build" && env.VITE_DEV_AUTH === "1") {
    throw new Error("DEV authentication must be disabled for every build");
  }
  return {
    base: "/miniapp/",
    server: {
      proxy: {
        "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
      },
    },
    test: {
      environment: "jsdom",
      globals: true,
      include: ["src/**/*.test.tsx"],
    },
  };
});
