"use client";

import type { ReactNode } from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/client-api";
import { mediaContentUrl } from "@/lib/api";

/** window.prompt yerine gerçek diyalog. */
function PromptDialog({
  title,
  placeholder,
  optional,
  confirmLabel,
  onConfirm,
  onClose,
}: {
  title: string;
  placeholder?: string;
  optional?: boolean;
  confirmLabel: string;
  onConfirm: (value: string) => void;
  onClose: () => void;
}) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement | null>(null);
  useEffect(() => {
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-background/70 p-4 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-full max-w-md rounded-2xl border border-border bg-surface p-5 shadow-xl">
        <p className="text-sm font-semibold">{title}</p>
        <textarea
          ref={ref}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder={placeholder}
          rows={3}
          className="mt-3 w-full resize-none rounded-xl border border-border bg-surface-2 px-3 py-2 text-sm outline-none placeholder:text-muted focus:border-accent"
        />
        <div className="mt-4 flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg px-3.5 py-2 text-sm text-muted transition-colors hover:text-foreground"
          >
            Vazgeç
          </button>
          <button
            type="button"
            disabled={!optional && !value.trim()}
            onClick={() => onConfirm(value.trim())}
            className="rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-accent-fg transition-opacity hover:opacity-90 disabled:opacity-40"
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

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
  "Toplantı gündemi hazırla",
  "Müşteriye briefing hazırla",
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
      nodes.push(<code key={key} className="rounded bg-background px-1 py-0.5 text-[13px]">{tok.slice(1, -1)}</code>);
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
      <path d="M12 3.2c.5 3.9 1.9 5.3 5.8 5.8-3.9.5-5.3 1.9-5.8 5.8-.5-3.9-1.9-5.3-5.8-5.8 3.9-.5 5.3-1.9 5.8-5.8Z" fill="currentColor" />
      <path d="M18.4 15.2c.25 1.95.95 2.65 2.9 2.9-1.95.25-2.65.95-2.9 2.9-.25-1.95-.95-2.65-2.9-2.9 1.95-.25 2.65-.95 2.9-2.9Z" fill="currentColor" opacity="0.7" />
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
  const [refreshKey, setRefreshKey] = useState(0);
  const [dialog, setDialog] = useState<{
    kind: "changes" | "reject";
    id: string;
    label: string;
  } | null>(null);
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
          list[0] ?? (await api.post<Session>("/api/v1/chat/sessions", { project_id: projectId, title: "Sohbet" }));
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

  const recordEvent = useCallback(
    async (text2: string) => {
      if (!session) return;
      try {
        await api.post(`/api/v1/chat/sessions/${session.id}/events`, { text: text2 });
        await loadMessages(session.id);
      } catch {
        /* yoksay */
      }
      setRefreshKey((k) => k + 1);
    },
    [session, loadMessages],
  );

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
      setRefreshKey((k) => k + 1);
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

  async function approve(id: string, label?: string) {
    try {
      await api.post(`/api/v1/approvals/${id}/approve`);
      setActed((a) => ({ ...a, [id]: "Onaylandı" }));
      await recordEvent(`"${label ?? id.slice(0, 8)}" içeriğini onayladın.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Onaylanamadı");
    }
  }

  async function requestChanges(id: string, note: string, label?: string) {
    try {
      await api.post(`/api/v1/approvals/${id}/request-changes`, { note });
      setActed((a) => ({ ...a, [id]: "Değişiklik istendi" }));
      await recordEvent(`"${label ?? id.slice(0, 8)}" için değişiklik istedin: ${note}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "İşlem başarısız");
    }
  }
  async function reject(id: string, reason: string, label?: string) {
    try {
      await api.post(`/api/v1/approvals/${id}/reject`, { comment: reason || null });
      setActed((a) => ({ ...a, [id]: "Yayınlanmayacak" }));
      await recordEvent(`"${label ?? id.slice(0, 8)}" içeriğini yayınlanmayacak olarak işaretledin.`);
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
      await recordEvent(`${ids.length} içeriği toplu onayladın.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Toplu onay başarısız");
    }
  }

  const visible = messages.filter(
    (m) => m.role !== "tool" && !(m.role === "assistant" && !m.content && !m.cards?.length),
  );

  return (
    <div className="flex h-full gap-4">
      {dialog ? (
        <PromptDialog
          title={
            dialog.kind === "changes"
              ? "Değişiklik notu — müşteri ne istiyor?"
              : "Neden yayınlanmayacak? (opsiyonel)"
          }
          optional={dialog.kind === "reject"}
          confirmLabel={dialog.kind === "changes" ? "Değişiklik iste" : "İşaretle"}
          onConfirm={(value) => {
            const { kind, id, label } = dialog;
            setDialog(null);
            if (kind === "changes") void requestChanges(id, value, label);
            else void reject(id, value, label);
          }}
          onClose={() => setDialog(null)}
        />
      ) : null}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden rounded-2xl border border-border bg-surface">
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
                if (m.role === "event") {
                  return (
                    <div key={m.id} className="acs-rise flex justify-center">
                      <span className="rounded-full border border-border bg-surface-2 px-3 py-1 text-[11px] text-muted">
                        {m.content}
                      </span>
                    </div>
                  );
                }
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
                        <LiveCard
                          key={i}
                          descriptor={card}
                          projectId={projectId}
                          refreshKey={refreshKey}
                          acted={acted}
                          onApprove={approve}
                          onRequestChanges={(id, label) =>
                            setDialog({ kind: "changes", id, label: label ?? "" })
                          }
                          onReject={(id, label) =>
                            setDialog({ kind: "reject", id, label: label ?? "" })
                          }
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

      <WorkspaceRail projectId={projectId} refreshKey={refreshKey} />
    </div>
  );
}

/** Kanonik durumdan CANLI yeniden çekilebilen kart türleri. */
const LIVE_TYPES = new Set(["brief", "approvals", "requests", "decisions", "holidays", "plan"]);

/** Bir mesajdaki kartı, kanonik durumdan CANLI olarak yeniden çeker. */
function LiveCard({
  descriptor,
  projectId,
  refreshKey,
  acted,
  onApprove,
  onRequestChanges,
  onReject,
  onApproveAll,
}: {
  descriptor: Card;
  projectId: string;
  refreshKey: number;
  acted: Record<string, string>;
  onApprove: (id: string, label?: string) => void;
  onRequestChanges: (id: string, label?: string) => void;
  onReject: (id: string, label?: string) => void;
  onApproveAll: (ids: string[]) => void;
}) {
  const [live, setLive] = useState<Card | null>(null);
  const [loaded, setLoaded] = useState(false);
  const isLive = LIVE_TYPES.has(descriptor.type);

  useEffect(() => {
    if (!isLive) return;
    let active = true;
    api
      .post<{ card: Card | null }>("/api/v1/chat/cards", {
        type: descriptor.type,
        project_id: projectId || null,
        run_id: (descriptor.run_id as string) ?? null,
      })
      .then((r) => {
        if (!active) return;
        setLive(r.card ?? null);
        setLoaded(true);
      })
      .catch(() => {
        if (active) setLoaded(true);
      });
    return () => {
      active = false;
    };
  }, [isLive, descriptor.type, descriptor.run_id, projectId, refreshKey]);

  if (!isLive) {
    return (
      <CardView
        card={descriptor}
        acted={acted}
        onApprove={onApprove}
        onRequestChanges={onRequestChanges}
        onReject={onReject}
        onApproveAll={onApproveAll}
      />
    );
  }
  if (!loaded) {
    return <div className="h-14 animate-pulse rounded-xl border border-border bg-surface-2" />;
  }
  if (live === null) {
    return <EmptyCard type={descriptor.type} />;
  }
  return (
    <CardView
      card={live}
      acted={acted}
      onApprove={onApprove}
      onRequestChanges={onRequestChanges}
      onReject={onReject}
      onApproveAll={onApproveAll}
    />
  );
}

function EmptyCard({ type }: { type: string }) {
  const label =
    type === "approvals"
      ? "Onay bekleyen içerik yok."
      : type === "requests"
        ? "Kayıtlı istek yok."
        : type === "decisions"
          ? "Henüz karar yok."
          : type === "holidays"
            ? "Yaklaşan özel gün yok."
            : type === "plan"
              ? "Plan bulunamadı."
              : "Güncel veri yok.";
  return (
    <div className="rounded-xl border border-dashed border-border bg-surface-2 px-3.5 py-2.5 text-sm text-muted">
      {label}
    </div>
  );
}

function WorkspaceRail({ projectId, refreshKey }: { projectId: string; refreshKey: number }) {
  const [brief, setBrief] = useState<{ calendar?: { upcoming_count?: number; empty_days?: unknown[] }; performance?: { published?: number; total_interactions?: number } } | null>(null);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [requests, setRequests] = useState<{ title: string; kind: string; status: string }[]>([]);

  useEffect(() => {
    if (!projectId) return;
    let active = true;
    const load = async () => {
      try {
        const [b, a, r] = await Promise.all([
          api.post<{ card: Card | null }>("/api/v1/chat/cards", { type: "brief", project_id: projectId }),
          api.post<{ card: Card | null }>("/api/v1/chat/cards", { type: "approvals", project_id: projectId }),
          api.post<{ card: Card | null }>("/api/v1/chat/cards", { type: "requests", project_id: projectId }),
        ]);
        if (!active) return;
        setBrief((b.card?.data as typeof brief) ?? null);
        setApprovals((a.card?.items as ApprovalItem[]) ?? []);
        setRequests((r.card?.items as typeof requests) ?? []);
      } catch {
        /* yoksay */
      }
    };
    void load();
    const timer = setInterval(load, 8000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [projectId, refreshKey]);

  return (
    <aside className="hidden w-72 shrink-0 flex-col gap-3 xl:flex">
      <div className="rounded-2xl border border-border bg-surface p-4">
        <div className="flex items-center gap-2">
          <span className="h-1.5 w-1.5 rounded-full bg-success" />
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">İş Masası</p>
          <span className="ml-auto text-[10px] uppercase tracking-wide text-muted">canlı</span>
        </div>

        <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm">
          <div className="col-span-2 flex items-baseline justify-between">
            <dt className="text-muted">Planlı içerik (14 gün)</dt>
            <dd className="font-medium tabular-nums">{brief?.calendar?.upcoming_count ?? 0}</dd>
          </div>
          <div className="col-span-2 flex items-baseline justify-between">
            <dt className="text-muted">Boş gün</dt>
            <dd className="font-medium tabular-nums">{brief?.calendar?.empty_days?.length ?? 0}</dd>
          </div>
          <div className="col-span-2 flex items-baseline justify-between">
            <dt className="text-muted">Yayınlanan</dt>
            <dd className="font-medium tabular-nums">{brief?.performance?.published ?? 0}</dd>
          </div>
          <div className="col-span-2 flex items-baseline justify-between">
            <dt className="text-muted">Toplam etkileşim</dt>
            <dd className="font-medium tabular-nums">{brief?.performance?.total_interactions ?? 0}</dd>
          </div>
        </dl>
      </div>

      <div className="rounded-2xl border border-border bg-surface p-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">
          Onay bekleyen · {approvals.length}
        </p>
        <ul className="mt-2 space-y-1 text-sm">
          {approvals.slice(0, 4).map((a) => (
            <li key={a.id} className="truncate text-foreground/90">
              {a.label ?? a.id.slice(0, 8)}
            </li>
          ))}
          {approvals.length === 0 ? <li className="text-muted">Yok</li> : null}
          {approvals.length > 4 ? <li className="text-muted">+{approvals.length - 4} daha</li> : null}
        </ul>
      </div>

      <div className="rounded-2xl border border-border bg-surface p-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">
          İstekler · {requests.length}
        </p>
        <ul className="mt-2 space-y-1 text-sm">
          {requests.slice(0, 4).map((r, i) => (
            <li key={i} className="flex items-baseline justify-between gap-2">
              <span className="truncate text-foreground/90">{r.title}</span>
              <span className="shrink-0 text-[10px] uppercase tracking-wide text-muted">{r.status}</span>
            </li>
          ))}
          {requests.length === 0 ? <li className="text-muted">Yok</li> : null}
        </ul>
      </div>
    </aside>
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
  onApprove: (id: string, label?: string) => void;
  onRequestChanges: (id: string, label?: string) => void;
  onReject: (id: string, label?: string) => void;
  onApproveAll: (ids: string[]) => void;
}) {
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
                {h.kind === "observance" ? <span className="ml-2 text-[10px] uppercase tracking-wide text-muted">temalı</span> : null}
              </span>
            </li>
          ))}
        </ul>
        {items.length > shown.length ? <p className="mt-2 text-xs text-muted">+{items.length - shown.length} daha</p> : null}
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
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">Onay bekleyen {items.length}</p>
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
                    <button type="button" onClick={() => onApprove(a.id, a.label ?? undefined)} className="rounded-lg bg-success px-2.5 py-1 text-xs font-medium text-black">
                      Onayla
                    </button>
                    <button type="button" onClick={() => onRequestChanges(a.id, a.label ?? undefined)} className="rounded-lg border border-danger/50 px-2.5 py-1 text-xs text-danger">
                      Değişiklik iste
                    </button>
                    <button type="button" onClick={() => onReject(a.id, a.label ?? undefined)} className="rounded-lg border border-border px-2.5 py-1 text-xs text-muted">
                      Yayınlanmasın
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
        {items.length > shown.length ? <p className="mt-2 text-xs text-muted">+{items.length - shown.length} daha</p> : null}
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

  if (card.type === "tours") {
    const items = (card.items as { id: string; name: string; destination: string | null; price: number | null; currency: string | null; start_date: string | null; duration_days: number | null }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Turlar</p>
        <ul className="mt-2 space-y-1.5">
          {items.map((t) => (
            <li key={t.id} className="flex items-baseline justify-between gap-3">
              <span className="truncate">
                {t.name} <span className="text-muted">· {t.destination ?? "-"}</span>
              </span>
              <span className="shrink-0 tabular-nums text-muted">
                {t.price != null ? `${t.price.toLocaleString("tr-TR")} ${t.currency ?? ""}` : ""}
                {t.duration_days ? ` · ${t.duration_days}g` : ""}
              </span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "tour") {
    const t = card.tour as { name: string; destination: string | null; duration_days: number | null; price: number | null; currency: string | null; inclusions: string[]; exclusions: string[]; itinerary_count: number; campaign_goal: string | null };
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">{t.name}</p>
        <p className="mt-1 text-muted">
          {t.destination ?? "-"} · {t.duration_days ?? "?"} gün
          {t.price != null ? ` · ${t.price.toLocaleString("tr-TR")} ${t.currency ?? ""}` : ""}
        </p>
        {t.campaign_goal ? <p className="mt-1 text-muted">Hedef: {t.campaign_goal}</p> : null}
        {t.inclusions.length || t.exclusions.length ? (
          <p className="mt-1 text-muted">
            Dahil: {t.inclusions.length} · Hariç: {t.exclusions.length} · Program: {t.itinerary_count}
          </p>
        ) : null}
      </div>
    );
  }

  if (card.type === "calendar") {
    const items = (card.items as { date: string | null; kind: string; status: string }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Takvim</p>
        <ul className="mt-2 space-y-1">
          {items.map((c, i) => (
            <li key={i} className="flex items-baseline justify-between gap-3">
              <span className="tabular-nums text-muted">{c.date ?? "-"}</span>
              <span className="truncate">{c.kind}</span>
              <span className="shrink-0 text-[10px] uppercase tracking-wide text-muted">{c.status}</span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "designs") {
    const items = (card.items as { id: string; kind: string; status: string; media_id: string }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Tasarımlar</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {items.map((d) => (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              key={d.id}
              src={mediaContentUrl(d.media_id)}
              alt=""
              title={`${d.kind} · ${d.status}`}
              className="h-20 w-16 rounded-lg border border-border object-cover"
              onError={(e) => {
                (e.currentTarget as HTMLImageElement).style.display = "none";
              }}
            />
          ))}
        </div>
      </div>
    );
  }

  if (card.type === "videos") {
    const items = (card.items as { id: string; title: string; status: string }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Videolar</p>
        <ul className="mt-2 space-y-1">
          {items.map((v) => (
            <li key={v.id} className="flex items-baseline justify-between gap-3">
              <span className="truncate">{v.title}</span>
              <span className="shrink-0 text-[10px] uppercase tracking-wide text-muted">{v.status}</span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "metrics") {
    const items = (card.items as { platform: string; url: string | null; interactions: number; likes: number | null; reach: number | null; views: number | null }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">
          Performans · toplam {String(card.total ?? 0)}
        </p>
        <ul className="mt-2 space-y-1.5">
          {items.slice(0, 6).map((m, i) => (
            <li key={i} className="flex items-baseline justify-between gap-3">
              {m.url ? (
                <a href={m.url} target="_blank" rel="noreferrer" className="truncate text-accent underline underline-offset-2">
                  {m.platform}
                </a>
              ) : (
                <span>{m.platform}</span>
              )}
              <span className="shrink-0 tabular-nums text-muted">
                {m.interactions} etk. · {m.likes ?? 0} beğeni · {m.reach ?? m.views ?? 0} erişim
              </span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "brand") {
    const d = card.data as { tone: string | null; summary: string | null; likes: string[]; rejects: string[]; insights: string[]; cadence: Record<string, unknown>; autonomy: string | null };
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Marka Profili</p>
        {d.tone ? <p className="mt-1">Ton: {d.tone}</p> : null}
        {d.summary ? <p className="mt-1 text-muted">{d.summary}</p> : null}
        {d.likes.length ? <p className="mt-1 text-muted">Beğenilen: {d.likes.slice(0, 3).join("; ")}</p> : null}
        {d.rejects.length ? <p className="mt-1 text-muted">Kaçınılacak: {d.rejects.slice(0, 3).join("; ")}</p> : null}
        {d.insights.length ? <p className="mt-1 text-muted">İçgörüler: {d.insights.slice(0, 3).join("; ")}</p> : null}
      </div>
    );
  }

  if (card.type === "media") {
    const items = (card.items as { media_id: string }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Üretilen Görseller</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {items.map((m, i) => (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              key={i}
              src={mediaContentUrl(m.media_id)}
              alt=""
              className="h-24 w-24 rounded-lg border border-border object-cover"
              onError={(e) => {
                (e.currentTarget as HTMLImageElement).style.display = "none";
              }}
            />
          ))}
        </div>
      </div>
    );
  }

  if (card.type === "text") {
    const title = String(card.title ?? "Metin");
    const body = String(card.text ?? "");
    return (
      <div className={shell}>
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">{title}</p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => void navigator.clipboard?.writeText(body)}
              className="rounded-md border border-border px-2 py-0.5 text-[11px] text-muted hover:text-foreground"
            >
              Kopyala
            </button>
            <button
              type="button"
              onClick={() => {
                const blob = new Blob([body], { type: "text/plain;charset=utf-8" });
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = `${title.replace(/\s+/g, "_")}.txt`;
                a.click();
                URL.revokeObjectURL(url);
              }}
              className="rounded-md border border-border px-2 py-0.5 text-[11px] text-muted hover:text-foreground"
            >
              İndir
            </button>
          </div>
        </div>
        <p className="mt-1.5 whitespace-pre-wrap text-foreground/95">{body}</p>
      </div>
    );
  }

  if (card.type === "jobs") {
    const items = (card.items as { type: string; status: string; progress: number; stage: string | null }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Arka Plan İşleri</p>
        <ul className="mt-2 space-y-1">
          {items.map((j, i) => (
            <li key={i} className="flex items-baseline justify-between gap-3">
              <span className="truncate">{j.type} · {j.stage ?? ""}</span>
              <span className="shrink-0 text-[10px] uppercase tracking-wide text-muted">
                {j.status} %{j.progress}
              </span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "activity") {
    const items = (card.items as { action: string; entity_type: string | null; at: string | null }[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Son İşlemler</p>
        <ul className="mt-2 space-y-1">
          {items.map((a, i) => (
            <li key={i} className="flex items-baseline justify-between gap-3">
              <span className="truncate">
                {a.action} <span className="text-muted">{a.entity_type ?? ""}</span>
              </span>
              <span className="shrink-0 tabular-nums text-[10px] text-muted">
                {a.at ? new Date(a.at).toLocaleString("tr-TR") : ""}
              </span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "meeting") {
    const status = (card.status as { planned: number; empty_days: number; published: number; interactions: number; pending: number }) ?? { planned: 0, empty_days: 0, published: 0, interactions: 0, pending: 0 };
    const holidays = (card.holidays as { date: string; name: string }[]) ?? [];
    const tours = (card.tours as { name: string; destination: string | null; start_date: string | null }[]) ?? [];
    const suggestions = (card.suggestions as string[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">Haftalık Toplantı Gündemi</p>
        <dl className="mt-2 grid grid-cols-2 gap-x-6 gap-y-1.5">
          <div className="flex items-baseline justify-between gap-2"><dt className="text-muted">Planlı içerik</dt><dd className="tabular-nums font-medium">{status.planned}</dd></div>
          <div className="flex items-baseline justify-between gap-2"><dt className="text-muted">Boş gün</dt><dd className="tabular-nums font-medium">{status.empty_days}</dd></div>
          <div className="flex items-baseline justify-between gap-2"><dt className="text-muted">Yayınlanan</dt><dd className="tabular-nums font-medium">{status.published}</dd></div>
          <div className="flex items-baseline justify-between gap-2"><dt className="text-muted">Onay bekleyen</dt><dd className="tabular-nums font-medium">{status.pending}</dd></div>
        </dl>
        {holidays.length ? (
          <>
            <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">Yaklaşan özel günler</p>
            <ul className="mt-1 space-y-0.5">
              {holidays.map((h, i) => (
                <li key={i}><span className="tabular-nums text-muted">{h.date}</span> · {h.name}</li>
              ))}
            </ul>
          </>
        ) : null}
        {tours.length ? (
          <>
            <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">Turlar</p>
            <ul className="mt-1 space-y-0.5">
              {tours.map((t, i) => (
                <li key={i}>{t.name}{t.destination ? ` · ${t.destination}` : ""}{t.start_date ? ` · ${t.start_date}` : ""}</li>
              ))}
            </ul>
          </>
        ) : null}
        <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">Öneriler</p>
        <ul className="mt-1 list-disc space-y-0.5 pl-5 marker:text-muted">
          {suggestions.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "notes") {
    const items = (card.items as string[]) ?? [];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">{String(card.title ?? "Notlar")}</p>
        <ul className="mt-2 list-disc space-y-0.5 pl-5 marker:text-muted">
          {items.map((n, i) => (
            <li key={i}>{n}</li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "learnings") {
    const weights = (card.weights as { kind?: Record<string, number>; format?: Record<string, number> }) ?? {};
    const best = (card.best as { kind?: string; format?: string; platform?: string }) ?? {};
    const dims: [string, Record<string, number> | undefined][] = [
      ["Tür", weights.kind],
      ["Format", weights.format],
    ];
    return (
      <div className={shell}>
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">
          Öğrenilen Performans · {String(card.samples ?? 0)} kayıt
        </p>
        <p className="mt-1.5">
          En iyi: <span className="font-medium">{best.kind ?? "-"}</span> ·{" "}
          <span className="font-medium">{best.format ?? "-"}</span> ·{" "}
          <span className="font-medium">{best.platform ?? "-"}</span>
        </p>
        {dims.map(([label, values]) =>
          values && Object.keys(values).length ? (
            <div key={label} className="mt-2">
              <p className="text-[11px] uppercase tracking-wide text-muted">{label}</p>
              <ul className="mt-1 space-y-1">
                {Object.entries(values).map(([k, v]) => (
                  <li key={k} className="flex items-center gap-2">
                    <span className="w-16 shrink-0 text-xs">{k}</span>
                    <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-border">
                      <span
                        className="block h-full rounded-full bg-accent"
                        style={{ width: `${Math.round((v as number) * 100)}%` }}
                      />
                    </span>
                    <span className="w-10 shrink-0 text-right text-[11px] tabular-nums text-muted">
                      {Math.round((v as number) * 100)}%
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null,
        )}
      </div>
    );
  }

  if (card.type === "community") {
    const items = (card.items as CommunityItemT[]) ?? [];
    return <CommunityCard items={items} />;
  }

  return null;
}

type CommunityItemT = {
  id: string;
  kind: string;
  author: string | null;
  text: string;
  status: string;
  draft_reply: string | null;
};

function CommunityCard({ items }: { items: CommunityItemT[] }) {
  const [list, setList] = useState<CommunityItemT[]>(items);
  const [busy, setBusy] = useState<string | null>(null);

  async function draft(id: string) {
    setBusy(id);
    try {
      const r = await api.post<CommunityItemT>(`/api/v1/community/${id}/draft`);
      setList((l) => l.map((x) => (x.id === id ? r : x)));
    } catch {
      /* yoksay */
    } finally {
      setBusy(null);
    }
  }
  async function setStatus(id: string, status: string) {
    setBusy(id);
    try {
      const r = await api.patch<CommunityItemT>(`/api/v1/community/${id}`, { status });
      setList((l) => l.map((x) => (x.id === id ? r : x)));
    } catch {
      /* yoksay */
    } finally {
      setBusy(null);
    }
  }

  const STATUS: Record<string, string> = {
    new: "Yeni",
    drafted: "Taslak",
    approved: "Onaylı",
    sent: "Gönderildi",
    ignored: "Yok sayıldı",
    needs_human: "İnsana devredildi",
    resolved: "Çözüldü",
  };

  return (
    <div className="rounded-xl border border-border bg-surface-2 p-3.5 text-sm">
      <p className="text-xs font-semibold uppercase tracking-wide text-muted">
        Topluluk · {list.length}
      </p>
      <div className="mt-2 divide-y divide-border">
        {list.map((it) => (
          <div key={it.id} className="py-2.5 first:pt-0 last:pb-0">
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-[11px] uppercase tracking-wide text-accent">
                {it.kind === "comment" ? "Yorum" : "DM"} · {it.author ?? "—"}
              </span>
              <span className="text-[10px] uppercase tracking-wide text-muted">
                {STATUS[it.status] ?? it.status}
              </span>
            </div>
            <p className="mt-0.5 text-[13px] text-foreground/90">{it.text}</p>
            {it.draft_reply ? (
              <p className="mt-1 rounded-lg border border-border bg-surface px-2 py-1.5 text-[13px]">
                <span className="text-muted">Taslak: </span>
                {it.draft_reply}
              </p>
            ) : null}
            <div className="mt-1.5 flex flex-wrap gap-2">
              {!it.draft_reply ? (
                <button
                  type="button"
                  disabled={busy === it.id}
                  onClick={() => draft(it.id)}
                  className="rounded-lg border border-border px-2.5 py-1 text-xs hover:border-accent/50 disabled:opacity-50"
                >
                  Taslak yaz
                </button>
              ) : null}
              {it.status !== "approved" && it.status !== "sent" ? (
                <button
                  type="button"
                  disabled={busy === it.id || !it.draft_reply}
                  onClick={() => setStatus(it.id, "approved")}
                  className="rounded-lg bg-success px-2.5 py-1 text-xs font-medium text-black disabled:opacity-50"
                >
                  Onayla
                </button>
              ) : null}
              {it.status !== "ignored" ? (
                <button
                  type="button"
                  disabled={busy === it.id}
                  onClick={() => setStatus(it.id, "needs_human")}
                  className="rounded-lg border border-warning/50 px-2.5 py-1 text-xs text-warning disabled:opacity-50"
                >
                  İnsana devret
                </button>
              ) : null}
              {it.status !== "ignored" ? (
                <button
                  type="button"
                  disabled={busy === it.id}
                  onClick={() => setStatus(it.id, "ignored")}
                  className="rounded-lg border border-border px-2.5 py-1 text-xs text-muted disabled:opacity-50"
                >
                  Yok say
                </button>
              ) : null}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
