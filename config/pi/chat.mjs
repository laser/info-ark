import { readFileSync } from "node:fs";

export default function chat(pi) {
  const systemPrompt = readFileSync(new URL("./chat.txt", import.meta.url), "utf8").trim();
  pi.on("before_agent_start", () => ({ systemPrompt }));
  pi.on("user_bash", () => ({
    result: { output: "Shell disabled in chat. Use info-ark agent for tools.", exitCode: 1,
              cancelled: true, truncated: false }
  }));
  pi.on("tool_call", () => ({ block: true, reason: "Chat has no tools." }));
}
