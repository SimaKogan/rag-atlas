"use client";
import { FormEvent, useEffect, useRef, useState } from "react";

type Source = { n: number; doc_id: string; content: string; score: number };
type Msg = { role: "user" | "assistant"; text: string; sources?: Source[]; grounded?: boolean };

function friendly(status: number, detail?: string): string {
  if (status === 401) return "The gateway rejected the API key. Check GATEWAY_API_KEY.";
  if (status === 429) return "Too many requests. Wait a minute and try again.";
  if (status === 502) return "The RAG service is unreachable.";
  if (status === 503) return "The ingestion queue is unavailable.";
  return detail ?? "Something went wrong.";
}

async function call(path: string, body: unknown) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(friendly(r.status, data.detail));
  return data;
}

function Answer({ m, idx }: { m: Msg; idx: number }) {
  if (m.grounded === false) return <p className="refusal">{m.text}</p>;
  return (
    <p>
      {m.text.split(/(\[\d+\])/).map((part, i) =>
        /^\[\d+\]$/.test(part) ? (
          <a key={i} className="cite" href={`#src-${idx}-${part.slice(1, -1)}`}>{part.slice(1, -1)}</a>
        ) : (
          part
        )
      )}
    </p>
  );
}

export default function Home() {
  const [docs, setDocs] = useState<string[]>([]);
  const [docId, setDocId] = useState("");
  const [text, setText] = useState("");
  const [adding, setAdding] = useState(false);
  const [docError, setDocError] = useState("");
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, busy]);

  async function addDoc(e: FormEvent) {
    e.preventDefault();
    const id = docId.trim();
    setAdding(true);
    setDocError("");
    try {
      await call("/api/documents", { doc_id: id, text });
      setDocs((d) => [id, ...d.filter((x) => x !== id)]);
      setDocId("");
      setText("");
    } catch (err) {
      setDocError((err as Error).message);
    } finally {
      setAdding(false);
    }
  }

  async function onFile(f?: File) {
    if (!f) return;
    setDocId(f.name);
    setText(await f.text());
  }

  async function ask(e: FormEvent) {
    e.preventDefault();
    const question = q.trim();
    if (!question || busy) return;
    setMsgs((m) => [...m, { role: "user", text: question }]);
    setQ("");
    setBusy(true);
    setError("");
    try {
      const r = await call("/api/ask", { question });
      setMsgs((m) => [...m, { role: "assistant", text: r.answer, sources: r.sources, grounded: r.grounded }]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="app">
      <header>
        <h1>Atlas RAG</h1>
        <p>Add documents, then ask. Answers are cited; out-of-scope questions are refused.</p>
      </header>

      <section className="panel" aria-labelledby="kb">
        <h2 id="kb">Knowledge base</h2>
        <form onSubmit={addDoc}>
          <label className="file">
            Choose .txt / .md
            <input type="file" accept=".txt,.md" hidden onChange={(e) => onFile(e.target.files?.[0])} />
          </label>
          <input value={docId} onChange={(e) => setDocId(e.target.value)} placeholder="Document name" aria-label="Document name" required />
          <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste text…" aria-label="Document text" required />
          {docError && <p className="err" role="alert">{docError}</p>}
          <button disabled={adding}>{adding ? "Sending…" : "Add document"}</button>
        </form>
        <ul className="docs">
          {docs.map((d) => (
            <li key={d}><span>{d}</span><span className="muted">queued</span></li>
          ))}
        </ul>
      </section>

      <section className="panel chat" aria-labelledby="chat">
        <h2 id="chat">Ask</h2>
        <div className="log" aria-live="polite">
          {msgs.length === 0 && <p className="muted">Try: “How many vacation days do employees get?”</p>}
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.role === "user" ? "user" : "bot"}`}>
              {m.role === "user" ? <p>{m.text}</p> : <Answer m={m} idx={i} />}
              {m.sources?.map((s) => (
                <div key={s.n} id={`src-${i}-${s.n}`} className="src">
                  <b>[{s.n}] {s.doc_id}</b> · {s.score.toFixed(2)}<br />
                  <span>{s.content}</span>
                </div>
              ))}
            </div>
          ))}
          {busy && <div className="msg bot dots" aria-label="Thinking"><span /><span /><span /></div>}
          <div ref={end} />
        </div>
        {error && <p className="err" role="alert">{error}</p>}
        <form className="send" onSubmit={ask}>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Your question" aria-label="Question" />
          <button disabled={busy || q.trim().length < 3}>Ask</button>
        </form>
      </section>
    </main>
  );
}
