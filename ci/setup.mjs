import { vi } from "vitest";
import { Client } from "langsmith";

// Keep the real prompt templates. The registry lasts for a single test file.
const fixtures = vi.hoisted(() => new Map());
vi.spyOn(Client.prototype, "pushPrompt").mockImplementation(
  async (name, { object }) => fixtures.set(name, object)
);
vi.mock("langchain/hub", () => ({
  pull: async name => {
    if (!fixtures.has(name)) throw new Error("Missing local prompt");
    return fixtures.get(name);
  },
}));
