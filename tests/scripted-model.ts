import { createAssistantMessageEventStream } from "@earendil-works/pi-ai";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export default function (pi: ExtensionAPI) {
	pi.registerProvider("question-test", {
		api: "openai-completions",
		baseUrl: "http://127.0.0.1:1",
		apiKey: "test",
		models: [{
			id: "scripted", name: "Scripted", reasoning: false, input: ["text"],
			cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
			contextWindow: 8192, maxTokens: 1024,
		}],
		streamSimple(model, { messages }) {
			const latest = messages.at(-1);
			const result = latest?.role === "toolResult" ? latest.content[0] : undefined;
			const options = Array.from({ length: 30 }, (_, i) => ({ value: `item-${i + 1}`, label: `Option ${i + 1}` }));
			const message = {
				role: "assistant" as const,
				content: result
					? [{ type: "text" as const, text: `Test result: ${result.type === "text" ? result.text : "unexpected content"}` }]
					: [{
						type: "toolCall" as const, id: "question-test-call", name: "ask_user_question",
						arguments: { questions: [{ id: "choice", label: "Choice", type: "radio", prompt: "Pick a fixture option", options, allowOther: false }] },
					}],
				stopReason: result ? "stop" as const : "toolUse" as const,
				api: model.api, provider: model.provider, model: model.id, timestamp: Date.now(),
				usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
			};
			const stream = createAssistantMessageEventStream();
			stream.push({ type: "done", reason: message.stopReason, message });
			stream.end();
			return stream;
		},
	});
}
