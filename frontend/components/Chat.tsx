"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import type { ChatPart } from "@/lib/types";
import { useJson } from "./CompanyView";

type Turn = {
  role: "user" | "assistant";
  content: string;
  sources?: { url: string; title: string }[];
  error?: string;
};

function suggestions(page: string, name: string) {
  if (page.startsWith("company-")) {
    return [`What should I know about ${name} right now?`, "Why has it moved lately?",
      "Explain the volatility section"];
  }
  return {
    digest: ["Sum up the economy in three sentences", "What matters most for shares this week?",
      "What does the high yield spread tell me?"],
    equities: ["Which sectors are leading, and why?", "What stands out today?",
      "Is the rally broad or narrow?"],
    commodities: ["What is driving oil?", "Why does gold follow US interest rates?",
      "What stands out today?"],
    rates: ["What is the yield curve saying?", "What do markets expect the Fed to do?",
      "Explain breakeven inflation"],
    crypto: ["Why has Bitcoin moved lately?", "How closely does crypto follow shares?",
      "What is options expiry?"],
  }[page] ?? [];
}

/** Bold text only: everything else is shown exactly as written. */
function Inline({ text }: { text: string }) {
  return text.split(/(\*\*[^*]+\*\*)/).map((part, n) =>
    part.startsWith("**") && part.endsWith("**") && part.length > 4
      ? <b key={n}>{part.slice(2, -2)}</b> : <Fragment key={n}>{part}</Fragment>);
}

function Answer({ text }: { text: string }) {
  const blocks: { list: boolean; lines: string[] }[] = [];
  for (const line of text.split("\n")) {
    if (!line.trim()) continue;
    const list = /^\s*[-*] /.test(line);
    const content = list ? line.replace(/^\s*[-*] /, "") : line.replace(/^#+ /, "");
    const last = blocks[blocks.length - 1];
    if (list && last?.list) last.lines.push(content);
    else blocks.push({ list, lines: [content] });
  }
  return blocks.map((b, n) =>
    b.list
      ? <ul key={n}>{b.lines.map((l, m) => <li key={m}><Inline text={l} /></li>)}</ul>
      : <p key={n}><Inline text={b.lines[0]!} /></p>);
}

/** A chat that can see the page behind it. It keeps its place as the page changes. */
export function Chat({ page, name }: { page: string; name: string }) {
  const { body: status } = useJson<{ ready: boolean }>("/api/chat");
  const [open, setOpen] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const stop = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const opener = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    // In braces: newer browsers return a promise here, which React would call as a clean-up.
    end.current?.scrollIntoView({ block: "end" });
  }, [turns, busy, open]);
  useEffect(() => () => stop.current?.abort(), []);

  const close = () => {
    setOpen(false);
    setTimeout(() => opener.current?.focus(), 0);
  };

  const ask = async (question: string) => {
    if (!question.trim() || busy) return;
    const asked: Turn[] = [...turns, { role: "user", content: question.trim() }];
    setTurns([...asked, { role: "assistant", content: "" }]);
    setDraft("");
    setBusy("Thinking");
    const edit = (change: (t: Turn) => Turn) =>
      setTurns((all) => [...all.slice(0, -1), change(all[all.length - 1]!)]);
    const abort = new AbortController();
    stop.current = abort;
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        signal: abort.signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          page,
          // Failed questions have no answer, so leave the pair out of what Claude sees.
          messages: asked
            .filter((t, n) => t.content && !(t.role === "user" && n < asked.length - 1
              && !asked[n + 1]?.content))
            .slice(-40)
            .map((t) => ({ role: t.role, content: t.content.slice(0, 8000) })),
        }),
      });
      if (!response.ok || !response.body) throw new Error(String(response.status));
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let rest = "";
      for (;;) {
        const { value, done } = await reader.read();
        rest += value ?? "";
        const lines = rest.split("\n");
        rest = lines.pop() ?? "";
        for (const line of lines.filter(Boolean)) {
          const part = JSON.parse(line) as ChatPart;
          if (part.status) setBusy(part.status);
          if (part.text) {
            setBusy("Writing");
            edit((t) => ({ ...t, content: t.content + part.text }));
          }
          if (part.sources) edit((t) => ({ ...t, sources: part.sources }));
          if (part.error) edit((t) => ({ ...t, error: part.error }));
        }
        if (done) break;
      }
    } catch {
      edit((t) => ({
        ...t, error: abort.signal.aborted ? "Stopped." : "The dashboard did not answer. Try again.",
      }));
    } finally {
      setBusy(null);
      stop.current = null;
    }
  };

  if (!open) {
    return (
      <button ref={opener} type="button" className="ask" onClick={() => {
        setOpen(true);
        setTimeout(() => input.current?.focus(), 0);
      }}>
        Ask Claude
      </button>
    );
  }
  return (
    <div className="chat" role="dialog" aria-label="Ask Claude"
      onKeyDown={(e) => e.key === "Escape" && close()}>
      <div className="chat-top">
        <h2>Ask Claude</h2>
        {turns.length > 0 && !busy && (
          <button type="button" className="link" onClick={() => setTurns([])}>Clear</button>
        )}
        <button type="button" className="link" onClick={close}>Close</button>
      </div>

      <div className="chat-log" aria-live="polite">
        {status && !status.ready && (
          <p>
            To turn this on, create a key at{" "}
            <a href="https://platform.claude.com/settings/keys" target="_blank" rel="noreferrer">
              platform.claude.com
            </a>
            , then run ./start.command --key on your computer. Anthropic charges for each question.
          </p>
        )}
        {status?.ready && turns.length === 0 && (
          <>
            <p className="muted">
              Claude can see the {name} page and the rest of the dashboard, and can search the web.
            </p>
            <ul className="chat-ideas">
              {suggestions(page, name).map((q) => (
                <li key={q}><button type="button" onClick={() => void ask(q)}>{q}</button></li>
              ))}
            </ul>
          </>
        )}
        {turns.map((t, n) => (
          <div key={n} className={`turn ${t.role}`}>
            {t.role === "user" ? <p>{t.content}</p> : <Answer text={t.content} />}
            {t.sources && (
              <p className="muted small">
                Sources:{" "}
                {t.sources.map((s, m) => (
                  <Fragment key={s.url}>
                    {m > 0 && ", "}
                    <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a>
                  </Fragment>
                ))}
              </p>
            )}
            {t.error && <p className="chat-error">{t.error}</p>}
          </div>
        ))}
        {busy && <p className="muted" role="status">{busy}…</p>}
        <div ref={end} />
      </div>

      <form className="chat-form" onSubmit={(e) => {
        e.preventDefault();
        void ask(draft);
      }}>
        <textarea
          ref={input}
          rows={2}
          maxLength={4000}
          value={draft}
          disabled={!status?.ready}
          aria-label="Your question"
          placeholder={`Ask about ${name}`}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              void ask(draft);
            }
          }}
        />
        {busy
          ? <button type="button" className="button" onClick={() => stop.current?.abort()}>Stop</button>
          : <button type="submit" className="button" disabled={!draft.trim()}>Send</button>}
      </form>
    </div>
  );
}
