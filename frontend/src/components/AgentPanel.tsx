import { useState } from "react";
import { askAgent } from "../api/client";

interface AgentMessage {
  role: "user" | "agent";
  content: string;
  recommendedActions?: string[];
  toolsUsed?: string[];
  citedEventCount?: number;
  isError?: boolean;
}

const DEFAULT_SUGGESTED_PROMPTS = [
  "What are the highest risks today?",
  "Why is SKU-4471 at risk?",
  "What's our current overall risk score?",
  "Which shipments are likely to arrive late?",
];

const CASE_SUGGESTED_PROMPTS = [
  "Why does this case exist?",
  "What is the financial exposure and how was it calculated?",
  "What actions are available for this case?",
  "Draft a supplier escalation for this case.",
];

interface AgentPanelProps {
  caseNumber?: string;
}

export function AgentPanel({ caseNumber }: AgentPanelProps = {}) {
  const [messages, setMessages] = useState<AgentMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const suggestedPrompts = caseNumber ? CASE_SUGGESTED_PROMPTS : DEFAULT_SUGGESTED_PROMPTS;

  async function submitQuestion(question: string) {
    if (!question.trim() || loading) return;
    setMessages((prev) => [...prev, { role: "user", content: question }]);
    setInput("");
    setLoading(true);
    try {
      const result = await askAgent(question, caseNumber);
      setMessages((prev) => [
        ...prev,
        {
          role: "agent",
          content: result.answer,
          recommendedActions: result.recommended_actions,
          toolsUsed: result.tools_used,
          citedEventCount: result.cited_event_ids.length,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "agent", content: err instanceof Error ? err.message : "Something went wrong.", isError: true },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex h-full flex-col rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900/60 dark:shadow-none">
      <div className="border-b border-slate-200 px-4 py-3 dark:border-slate-800">
        <h2 className="text-sm font-semibold text-slate-800 dark:text-slate-200">
          {caseNumber ? `Copilot - ${caseNumber}` : "Ask the Copilot"}
        </h2>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
        {messages.length === 0 && (
          <div className="flex flex-wrap gap-2">
            {suggestedPrompts.map((prompt) => (
              <button
                key={prompt}
                onClick={() => submitQuestion(prompt)}
                className="rounded-full border border-slate-300 px-3 py-1.5 text-xs text-slate-600 hover:border-slate-400 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:border-slate-500 dark:hover:bg-slate-800"
              >
                {prompt}
              </button>
            ))}
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={msg.role === "user" ? "flex justify-end" : "flex justify-start"}>
            <div
              className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                msg.role === "user"
                  ? "bg-gradient-to-r from-blue-600 to-sky-500 text-white"
                  : msg.isError
                    ? "bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-300"
                    : "bg-slate-100 text-slate-900 dark:bg-slate-800 dark:text-slate-100"
              }`}
            >
              <p className="whitespace-pre-wrap">{msg.content}</p>
              {msg.recommendedActions && msg.recommendedActions.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {msg.recommendedActions.map((action, j) => (
                    <button
                      key={j}
                      className="rounded-md border border-emerald-300 bg-emerald-50 px-2 py-1 text-xs text-emerald-700 hover:bg-emerald-100 dark:border-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300 dark:hover:bg-emerald-900/50"
                    >
                      {action}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && <p className="text-xs text-slate-400 dark:text-slate-500">Agent is thinking...</p>}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitQuestion(input);
        }}
        className="flex gap-2 border-t border-slate-200 p-3 dark:border-slate-800"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about a facility, supplier, SKU, or lane..."
          className="flex-1 rounded-md border border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100 dark:placeholder:text-slate-600"
        />
        <button
          type="submit"
          disabled={loading}
          className="rounded-md bg-gradient-to-r from-blue-600 to-sky-500 px-4 py-2 text-sm font-medium text-white transition-transform hover:brightness-110 active:scale-[0.98] disabled:opacity-50"
        >
          Ask
        </button>
      </form>
    </div>
  );
}
