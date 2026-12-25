import { type FormEvent, useEffect, useRef, useState } from "react";
import { api, type Citation, messageOf, type RunStep } from "../api";

interface Message {
  from: "student" | "tutor";
  text: string;
  citations?: Citation[];
  runId?: number;
}

const EXAMPLES = [
  "Compare two ideas from my notes",
  "Quiz me with three questions",
  "What should I revise?",
];

export function Tutor() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [quick, setQuick] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // The braces matter: newer browsers return a promise here, and React would call it as cleanup.
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function send(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (!text || busy) return;
    setMessages((old) => [...old, { from: "student", text }]);
    setDraft("");
    setError("");
    setBusy(true);
    try {
      if (quick) {
        const reply = await api.ask(text);
        add({ from: "tutor", text: reply.answer, citations: reply.citations });
      } else {
        const reply = await api.sendMessage(text, conversationId);
        setConversationId(reply.conversation_id);
        add({
          from: "tutor",
          text: reply.answer,
          citations: reply.citations,
          runId: reply.run_id,
        });
      }
    } catch (problem) {
      setError(messageOf(problem));
      setDraft(text); // give the question back, so it can be sent again
    }
    setBusy(false);
  }

  const add = (message: Message) => setMessages((old) => [...old, message]);

  return (
    <>
      <div className="title-row">
        <h1>Tutor</h1>
        {messages.length > 0 && (
          <button
            disabled={busy}
            onClick={() => {
              setMessages([]);
              setConversationId(null);
            }}
          >
            New conversation
          </button>
        )}
      </div>

      {messages.length === 0 && (
        <div className="examples">
          {EXAMPLES.map((example) => (
            <button key={example} onClick={() => setDraft(example)}>
              {example}
            </button>
          ))}
        </div>
      )}

      <div className="chat" aria-live="polite">
        {messages.map((message, index) => (
          <article key={index} className={message.from}>
            {/* Plain text on purpose. A document could trick the model into writing a link or
                an image whose address leaks data, and React shows both as harmless text. */}
            <p>{message.text}</p>
            {message.citations?.map((citation) => (
              <details key={`${citation.document_title} ${citation.page}`}>
                <summary>
                  {citation.document_title}, p. {citation.page}
                </summary>
                <blockquote>{citation.snippet}</blockquote>
              </details>
            ))}
            {message.runId !== undefined && <Steps runId={message.runId} />}
          </article>
        ))}
        {busy && <p className="muted">{quick ? "Searching..." : "Working on it..."}</p>}
        <div ref={end} />
      </div>
      {error && <p role="alert">{error}</p>}

      <form className="composer" onSubmit={send}>
        <textarea
          aria-label="Message"
          placeholder="Ask about your documents"
          rows={2}
          maxLength={quick ? 2000 : 5000}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) void send(e);
          }}
        />
        <button className="primary" disabled={busy || !draft.trim()}>
          Send
        </button>
        <label className="quick">
          <input type="checkbox" checked={quick} onChange={(e) => setQuick(e.target.checked)} />
          Quick answer: one search, no memory of this conversation
        </label>
      </form>
    </>
  );
}

/** What the agent did for one answer. Loaded only when opened. */
function Steps({ runId }: { runId: number }) {
  const [steps, setSteps] = useState<RunStep[] | null>(null);
  const [error, setError] = useState("");

  function load() {
    if (steps) return;
    setError("");
    api.run(runId).then(
      (run) => setSteps(run.steps),
      (problem) => setError(messageOf(problem)),
    );
  }

  return (
    <details className="steps" onToggle={(e) => e.currentTarget.open && load()}>
      <summary>How the tutor got here</summary>
      {error && <p role="alert">{error}</p>}
      <ol>
        {steps?.map((step) => (
          <li key={step.step_index}>
            {step.tool_name ?? "answer"}
            {step.tool_input && <code>{JSON.stringify(step.tool_input)}</code>}
            {step.error && <span className="failed"> {step.error}</span>}
            <small> {(step.latency_ms / 1000).toFixed(1)} s</small>
          </li>
        ))}
      </ol>
    </details>
  );
}
