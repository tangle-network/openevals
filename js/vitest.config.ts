import { defineConfig } from "vitest/config";

const ci = ["CI", "GITHUB_ACTIONS", "BEELINK_GATE_RUN"].some(
  (name) => name in process.env
);
if (ci && !Reflect.get(process, "syntheticGuard")) {
  throw new Error("CI must run python3 ci/replay.py js");
}

export default defineConfig({
  test: {
    setupFiles: ci ? ["../ci/setup.mjs"] : ["dotenv/config"],
    testTimeout: 120000,
  },
});
