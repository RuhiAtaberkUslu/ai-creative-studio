"use client";

import type { ReactNode } from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/client-api";
import { mediaContentUrl } from "@/lib/api";

type Project = { id: string; name: string };
type Session = { id: string; project_id: string | null; title: string | null };
type Card = { type: string; [key: string]: unknown };
type Msg = {
  id: string;
  role: string;
  content: string;
  tool_name: string | null;
  cards: Card[];
  created_at: string;
};
type ApprovalItem = { id: string; label: string | null; state: string; media_id: string | null };

const SUGGESTIONS = [
  "Bu hafta ne durumdayız?",
  "Yaklaşan özel günler neler?",
  "Bu hafta için plan çıkar",
  "Onay bekleyenler var mı?",
];

const INLINE_RE = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g;

function renderInline(text: string, prefix: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  let last = 0;
  let i = 0;
  let match: RegExpExecArray | null;
  INLINE_RE.lastIndex = 0;
  while ((match = INLINE_RE.exec(text)) !== null) {
    if (match.index > last) nodes.push(text.slice(last, match.index));
    const tok = match[0];
    const key = `${prefix}-${i++}`;
    if (tok.startsWith("**")) {
      nodes.push(<strong key={key} className="font-semibold">{tok.slice(2, -2)}</strong>);
    } else if (tok.startsWith("`")) {
      nodes.push(
        <code key={key} className="rounded bg-background px-1 py-0.5 text-[13px]">
          {tok.slice(1, -1)}
        </code>,
      );
    } else if (tok.startsWith("[")) {
      const mm = /\[([^\]]+)\]\(([^)]+)\)/.exec(tok);
      nodes.push(
        <a key={key} href={mm?.[2]} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-2">
          {mm?.[1]}
        </a>,
      );
    } else {
      nodes.push(<em key={key}>{tok.slice(1, -1)}</em>);
    }
    last = match.index + tok.length;
  }
  if (last < text.length) nodes.push(text.slice(last));
  return nodes;
}

function Markdown({ text }: { text: string }) {
  const lines = text.replace(/\r/g, "").split("\n");
  const blocks: ReactNode[] = [];
  let list: string[] = [];
  const flush = () => {
    if (list.length) {
      const key = `ul-${blocks.length}`;
      blocks.push(
        <ul key={key} className="list-disc space-y-1 pl-5 marker:text-muted">
          {list.map((t, i) => (
            <li key={i}>{renderInline(t, `${key}-${i}`)}</li>
          ))}
        </ul>,
      );
      list = [];
    }
  };
  lines.forEach((raw, idx) => {
    const line = raw.trimEnd();
    if (/^\s*[-*•]\s+/.test(line)) {
      list.push(line.replace(/^\s*[-*•]\s+/, ""));
      return;
    }
    flush();
    if (line.trim() === "") {
      blocks.push(<div key={`sp-${idx}`} className="h-2" />);
      return;
    }
    blocks.push(
      <p key={`p-${idx}`} className="leading-relaxed">
        {renderInline(line, `p-${idx}`)}
      </p>,
    );
  });
  flush();
  return <div className="space-y-0.5">{blocks}</div>;
}

function SparkleMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path
        d="M12 3.2c.5 3.9 1.9 5.3 5.8 5.8-3.9.5-5.3 1.9-5.8 5.8-.5-3.9-1.9-5.3-5.8-5.8 3.9-.5 5.3-1.9 5.8-5.8Z"
        fill="currentColor"
      />
      <path
        d="M18.4 15.2c.25 1.95.95 2.65 2.9 2.9-1.95.25-2.65.95-2.9 2.9-.25-1.95-.95-2.65-2.9-2.9 1.95-.25 2.65-.95 2.9-2.9Z"
        fill="currentColor"
        opacity="0.7"
      />
    </svg>
  );
}

function SendIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path d="M12 19V5m0 0-6 6m6-6 6 6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function timeOf(value: string): string {
  try {
    return new Date(value).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

export function ChatRoom() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [session, setSession] = useState<Session | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [acted, setActed] = useState<Record<string, string>>({});
  const endRef = useRef<HTMLDivElement | null>(null);
  const taRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    api
      .get<Project[]>("/api/v1/projects?limit=50")
      .then((list) => {
        setProjects(list);
        if (list[0]) setProjectId(list[0].id);
      })
      .catch(() => setProjects([]));
  }, []);

  const loadMessages = useCallback(async (sid: string) => {
    try {
      const msgs = await api.get<Msg[]>(`/api/v1/chat/sessions/${sid}/messages`);
      setMessages(msgs);
    } catch {
      /* yoksay */
    }
  }, []);

  useEffect(() => {
    if (!projectId) return;
    let active = true;
    (async () => {
      try {
        const list = await api.get<Session[]>(`/api/v1/chat/sessions?project_id=${projectId}`);
        const activeSession =
          list[0] ??
          (await api.post<Session>("/api/v1/chat/sessions", { project_id: projectId, title: "Sohbet" }));
        if (!active) return;
        setSession(activeSession);
        await loadMessages(activeSession.id);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Sohbet açılamadı");
      }
    })();
    return () => {
      active = false;
    };
  }, [projectId, loadMessages]);

  useEffect(() => {
    if (!session) return;
    const timer = setInterval(() => void loadMessages(session.id), 5000);
    return () => clearInterval(timer);
  }, [session, loadMessages]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function sendText(value: string) {
    if (!session || !value.trim() || busy) return;
    setBusy(true);
    setError(null);
    setMessages((m) => [
      ...m,
      { id: `local-${Date.now()}`, role: "user", content: value, tool_name: null, cards: [], created_at: new Date().toISOString() },
    ]);
    try {
      await api.post(`/api/v1/chat/sessions/${session.id}/messages`, { text: value });
      await loadMessages(session.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Mesaj gönderilemedi");
    } finally {
      setBusy(false);
    }
  }

  function submit() {
    const value = text;
    setText("");
    if (taRef.current) taRef.current.style.height = "auto";
    void sendText(value);
  }

  async function approve(id: string) {
    try {
      await api.post(`/api/v1/approvals/${id}/approve`);
      setActed((a) => ({ ...a, [id]: "Onaylandı" }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Onaylanamadı");
    }
  }
  async function requestChanges(id: string) {
    const note = window.prompt("Değişiklik notu (müşteri ne istiyor?):");
    if (!note) return;
    try {
      await api.post(`/api/v1/approvals/${id}/request-changes`, { note });
      setActed((a) => ({ ...a, [id]: "Değişiklik istendi" }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "İşlem başarısız");
    }
  }
  async function reject(id: string) {
    const reason = window.prompt("Neden yayınlanmayacak? (opsiyonel)") ?? "";
    try {
      await api.post(`/api/v1/approvals/${id}/reject`, { comment: reason || null });
      setActed((a) => ({ ...a, [id]: "Yayınlanmayacak" }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "İşlem başarısız");
    }
  }
  async function approveAll(ids: string[]) {
    try {
      await api.post("/api/v1/approvals/bulk-approve", { approval_ids: ids });
      setActed((a) => {
        const next = { ...a };
        ids.forEach((i) => (next[i] = "Onaylandı"));
        return next;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Toplu onay başarısız");
    }
  }

  const visible = messages.filter(
    (m) => m.role !== "tool" && !(m.role === "assistant" && !m.content && !m.cards?.length),
  );

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-2xl border border-border bg-surface">
      <header className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
        <div className="flex min-w-0 items-center gap-3">
          <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-accent text-accent-fg">
            <SparkleMark className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold leading-tight">Erova Asistanı</p>
            <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-muted">
              <span className="h-1.5 w-1.5 rounded-full bg-success" />
              çevrimiçi · sistem araçlarını kullanır
            </p>
          </div>
        </div>
        <select
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          className="max-w-[9rem] truncate rounded-lg border border-border bg-surface-2 px-2.5 py-1.5 text-xs outline-none focus:border-accent"
          aria-label="Proje"
        >
          {projects.length === 0 ? <option value="">Proje yok</option> : null}
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </header>

      <div className="flex-1 overflow-y-auto px-4 py-5 sm:px-6">
        {visible.length === 0 ? (
          <div className="mx-auto mt-10 max-w-md text-center">
            <div className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-accent text-accent-fg">
              <SparkleMark className="h-7 w-7" />
            </div>
            <h2 className="mt-4 text-lg font-semibold">Nasıl yardımcı olayım?</h2>
            <p className="mt-1 text-sm text-muted">
              Plan çıkarayım, özel günleri göstereyim, onayları yöneteyim. İstersen özel bir şey iste.
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => void sendText(s)}
                  disabled={busy || !session}
                  className="rounded-full border border-border bg-surface-2 px-3.5 py-1.5 text-sm text-foreground/90 transition-colors hover:border-accent/50 hover:text-foreground disabled:opacity-50"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="mx-auto flex max-w-2xl flex-col gap-4">
            {visible.map((m) => {
              if (m.role === "user") {
                return (
                  <div key={m.id} className="acs-rise flex justify-end">
                    <div className="flex max-w-[85%] flex-col items-end gap-1">
                      <div className="rounded-2xl rounded-tr-md bg-accent px-4 py-2.5 text-[15px] leading-relaxed text-accent-fg">
                        {m.content}
                      </div>
                      <time className="text-[11px] text-muted">{timeOf(m.created_at)}</time>
                    </div>
                  </div>
                );
              }
              return (
                <div key={m.id} className="acs-rise flex gap-3">
                  <div className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg border border-border bg-surface-2 text-accent">
                    <SparkleMark className="h-4 w-4" />
                  </div>
                  <div className="flex min-w-0 flex-1 flex-col gap-2">
                    {m.content ? (
                      <div className="rounded-2xl rounded-tl-md border border-border bg-surface-2 px-4 py-2.5 text-[15px] text-foreground/95">
                        <Markdown text={m.content} />
                      </div>
                    ) : null}
                    {m.cards?.map((card, i) => (
                      <CardView
                        key={i}
                        card={card}
                        acted={acted}
                        onApprove={approve}
                        onRequestChanges={requestChanges}
                        onReject={reject}
                        onApproveAll={approveAll}
                      />
                    ))}
                    <time className="text-[11px] text-muted">{timeOf(m.created_at)}</time>
                  </div>
                </div>
              );
            })}

            {busy ? (
              <div className="flex gap-3">
                <div className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg border border-border bg-surface-2 text-accent">
                  <SparkleMark className="h-4 w-4" />
                </div>
                <div className="flex items-center gap-1 rounded-2xl rounded-tl-md border border-border bg-surface-2 px-4 py-3">
                  {[0, 1, 2].map((d) => (
                    <span key={d} className="acs-dot h-1.5 w-1.5 rounded-full bg-muted" style={{ animationDelay: `${d * 0.15}s` }} />
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        )}
        <div ref={endRef} />
      </div>

      {error ? <p className="border-t border-border px-4 py-2 text-sm text-danger">{error}</p> : null}

      <div className="border-t border-border p-3">
        <div className="mx-auto flex max-w-2xl items-end gap-2 rounded-2xl border border-border bg-surface-2 p-1.5 transition-colors focus-within:border-accent/60">
          <textarea
            ref={taRef}
            value={text}
            rows={1}
            onChange={(e) => {
              setText(e.target.value);
              const el = e.target;
              el.style.height = "auto";
              el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit();
              }
            }}
            placeholder="Bir şey yaz… (Enter gönderir, Shift+Enter alt satır)"
            className="max-h-40 flex-1 resize-none bg-transparent px-2.5 py-2 text-[15px] leading-relaxed outline-none placeholder:text-muted"
          />
          <button
            type="button"
            onClick={submit}
            disabled={busy || !session || !text.trim()}
            aria-label="Gönder"
            className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-accent text-accent-fg transition-opacity disabled:opacity-40"
          >
            <SendIcon className="h-5 w-5" />
          </button>
        </div>
      </div>
    </div>
  );
}

function CardView({
  card,
  acted,
  onApprove,
  onRequestChanges,
  onReject,
  onApproveAll,
}: {
  card: Card;
  acted: Record<string, string>;
  onApprove: (id: string) => void;
  onRequestChanges: (id: string) => void;
  onReject: (id: string) => void;
  onApproveAll: (ids: string[]) => void;
}) {
  // Asistan turunun bir parçası gibi görünsün: aynı yüzey + ince çerçeve.
  const shell = "rounded-xl border border-border bg-surface-2 p-3.5 text-sm";

  if (card.type === "brief") {
    const data = card.data as {
      calendar?: { upcoming_count?: number; empty_days?: unknown[] };
      performance?: { published?: number; total_interactions?: number };
      pending_count?: number;
    };
    const rows: [string, number][] = [
      ["Planlı içerik (14 gün)", data.calendar?.upcoming_count ?? 0],
      ["Boş gün", data.calendar?.empty_days?.length ?? 0],
      ["Yayınlanan", data.performance?.published ?? 0],
      ["Toplam etkileşim", data.performance?.total_interactions ?? 0],
      ["Onay bekleyen", data.pending_count ?? 0],
    ];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Durum Özeti</p>
        <dl className="mt-2 grid grid-cols-2 gap-x-6 gap-y-1.5">
          {rows.map(([label, value]) => (
            <div key={label} className="flex items-baseline justify-between gap-2">
              <dt className="text-muted">{label}</dt>
              <dd className="font-medium tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      </div>
    );
  }

  if (card.type === "holidays") {
    const items = (card.items as { date: string; name: string; kind: string }[]) ?? [];
    const shown = items.slice(0, 8);
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Yaklaşan Özel Günler</p>
        <ul className="mt-2 space-y-1">
          {shown.map((h, i) => (
            <li key={i} className="flex items-baseline gap-3">
              <span className="w-24 shrink-0 tabular-nums text-muted">{h.date}</span>
              <span>
                {h.name}
                {h.kind === "observance" ? (
                  <span className="ml-2 text-[10px] uppercase tracking-wide text-muted">temalı</span>
                ) : null}
              </span>
            </li>
          ))}
        </ul>
        {items.length > shown.length ? (
          <p className="mt-2 text-xs text-muted">+{items.length - shown.length} daha</p>
        ) : null}
      </div>
    );
  }

  if (card.type === "decisions") {
    const items = (card.items as { kind: string; title: string; rationale: string | null }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Son Kararlar</p>
        <ul className="mt-2 space-y-1.5">
          {items.slice(0, 5).map((d, i) => (
            <li key={i}>
              <span className="mr-2 text-[10px] uppercase tracking-wide text-accent">{d.kind}</span>
              {d.title}
              {d.rationale ? <span className="block pl-3 text-muted">↳ {d.rationale}</span> : null}
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "approvals") {
    const items = (card.items as ApprovalItem[]) ?? [];
    const pendingIds = items.map((a) => a.id).filter((id) => !acted[id]);
    const shown = items.slice(0, 3);
    return (
      <div className={shell}>
        <div className="flex items-center justify-between gap-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">
            Onay bekleyen {items.length}
          </p>
          {pendingIds.length > 1 ? (
            <button
              type="button"
              onClick={() => onApproveAll(pendingIds)}
              className="rounded-lg bg-success px-2.5 py-1 text-xs font-medium text-black"
            >
              Tümünü onayla ({pendingIds.length})
            </button>
          ) : null}
        </div>
        <div className="mt-2 divide-y divide-border">
          {shown.map((a) => (
            <div key={a.id} className="flex items-center gap-3 py-2 first:pt-0 last:pb-0">
              {a.media_id ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={mediaContentUrl(a.media_id)}
                  alt=""
                  className="h-12 w-9 shrink-0 rounded-md border border-border object-cover"
                  onError={(e) => {
                    (e.currentTarget as HTMLImageElement).style.display = "none";
                  }}
                />
              ) : null}
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px]">{a.label ?? a.id.slice(0, 8)}</p>
                {acted[a.id] ? (
                  <p className="text-xs text-success">{acted[a.id]}</p>
                ) : (
                  <div className="mt-1.5 flex flex-wrap gap-2">
                    <button type="button" onClick={() => onApprove(a.id)} className="rounded-lg bg-success px-2.5 py-1 text-xs font-medium text-black">
                      Onayla
                    </button>
                    <button type="button" onClick={() => onRequestChanges(a.id)} className="rounded-lg border border-danger/50 px-2.5 py-1 text-xs text-danger">
                      Değişiklik iste
                    </button>
                    <button type="button" onClick={() => onReject(a.id)} className="rounded-lg border border-border px-2.5 py-1 text-xs text-muted">
                      Yayınlanmasın
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
        {items.length > shown.length ? (
          <p className="mt-2 text-xs text-muted">+{items.length - shown.length} daha</p>
        ) : null}
      </div>
    );
  }

  if (card.type === "requests") {
    const items = (card.items as { title: string; kind: string; status: string }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">İstekler</p>
        <ul className="mt-2 space-y-1">
          {items.map((r, i) => (
            <li key={i} className="flex items-baseline justify-between gap-3">
              <span className="truncate">{r.title}</span>
              <span className="shrink-0 text-[10px] uppercase tracking-wide text-muted">
                {r.kind} · {r.status}
              </span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "plan") {
    const items = (card.items as { index?: number; title: string; rationale: string | null }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Plan önerisi</p>
        {card.diagnosis ? <p className="mt-1.5 text-muted">{String(card.diagnosis)}</p> : null}
        <ul className="mt-2 space-y-1.5">
          {items.map((d, i) => (
            <li key={i} className="flex items-baseline gap-3">
              <span className="tabular-nums text-muted">{d.index ?? i + 1}.</span>
              <span>
                {d.title}
                {d.rationale ? <span className="block pl-4 text-muted">↳ {d.rationale}</span> : null}
              </span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  return null;
}
