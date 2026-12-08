"use client";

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

type ApprovalItem = {
  id: string;
  label: string | null;
  state: string;
  media_id: string | null;
};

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
        const list = await api.get<Session[]>(
          `/api/v1/chat/sessions?project_id=${projectId}`,
        );
        const active_session =
          list[0] ??
          (await api.post<Session>("/api/v1/chat/sessions", {
            project_id: projectId,
            title: "Sohbet",
          }));
        if (!active) return;
        setSession(active_session);
        await loadMessages(active_session.id);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Sohbet açılamadı");
      }
    })();
    return () => {
      active = false;
    };
  }, [projectId, loadMessages]);

  // Canlı senkron: açık oturum periyodik tazelenir.
  useEffect(() => {
    if (!session) return;
    const timer = setInterval(() => void loadMessages(session.id), 5000);
    return () => clearInterval(timer);
  }, [session, loadMessages]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send() {
    if (!session || !text.trim() || busy) return;
    const value = text;
    setText("");
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/v1/chat/sessions/${session.id}/messages`, { text: value });
      await loadMessages(session.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Mesaj gönderilemedi");
    } finally {
      setBusy(false);
    }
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
      await api.post(`/api/v1/approvals/${id}/reject`, {
        comment: reason || null,
      });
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

  const input =
    "rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm outline-none focus:border-accent";

  return (
    <div className="flex h-[calc(100vh-8rem)] gap-4">
      <aside className="hidden w-56 shrink-0 flex-col gap-3 md:flex">
        <label className="text-xs font-semibold uppercase tracking-wide text-muted">
          Proje
        </label>
        <select
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          className={input}
        >
          {projects.length === 0 ? <option value="">Proje yok</option> : null}
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <p className="text-[11px] text-muted">
          Sohbet, hesabın güncel durumunu görür; yaptığın değişiklikler tüm oturumlara yansır.
        </p>
      </aside>

      <section className="flex min-w-0 flex-1 flex-col rounded-xl border border-border bg-surface">
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {messages.length === 0 ? (
            <p className="mt-8 text-center text-sm text-muted">
              Merhaba! “Bu hafta ne durumdayız?”, “Yaklaşan özel günler neler?”,
              “Bu hafta için plan çıkar” gibi yaz; araçları kullanıp yanıtlarım.
            </p>
          ) : null}

          {messages.map((m) => {
            if (m.role === "tool") return null;
            const isUser = m.role === "user";
            const hasToolCall = m.role === "assistant" && !m.content;
            return (
              <div key={m.id} className={isUser ? "flex justify-end" : "flex justify-start"}>
                <div className="max-w-[85%] space-y-2">
                  {m.content ? (
                    <div
                      className={`rounded-2xl px-4 py-2 text-sm ${
                        isUser
                          ? "bg-accent text-accent-fg"
                          : "border border-border bg-surface-2"
                      }`}
                    >
                      {m.content}
                    </div>
                  ) : hasToolCall ? (
                    <div className="rounded-2xl border border-border bg-surface-2 px-3 py-1.5 text-xs text-muted">
                      araçlar çalıştırılıyor…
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
                </div>
              </div>
            );
          })}
          {busy ? <p className="text-xs text-muted">asistan yazıyor…</p> : null}
          <div ref={endRef} />
        </div>

        {error ? <p className="px-4 pb-1 text-sm text-danger">{error}</p> : null}
        <div className="flex gap-2 border-t border-border p-3">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send();
              }
            }}
            placeholder="Bir şey yaz…"
            className={`${input} flex-1`}
          />
          <button
            type="button"
            onClick={() => void send()}
            disabled={busy || !session || !text.trim()}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
          >
            Gönder
          </button>
        </div>
      </section>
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
  if (card.type === "brief") {
    const data = card.data as {
      calendar?: { upcoming_count?: number; empty_days?: unknown[] };
      performance?: { published?: number; total_interactions?: number };
      pending_count?: number;
    };
    return (
      <div className="rounded-xl border border-border bg-surface p-3 text-xs">
        <p className="font-medium">Durum Özeti</p>
        <p className="mt-1 text-muted">
          Planlı: {data.calendar?.upcoming_count ?? 0} · Boş gün:{" "}
          {data.calendar?.empty_days?.length ?? 0} · Yayın:{" "}
          {data.performance?.published ?? 0} · Etkileşim:{" "}
          {data.performance?.total_interactions ?? 0} · Onay bekleyen:{" "}
          {data.pending_count ?? 0}
        </p>
      </div>
    );
  }

  if (card.type === "holidays") {
    const items = (card.items as { date: string; name: string; kind: string }[]) ?? [];
    return (
      <div className="rounded-xl border border-border bg-surface p-3 text-xs">
        <p className="font-medium">Yaklaşan Özel Günler</p>
        <ul className="mt-1 space-y-0.5 text-muted">
          {items.slice(0, 10).map((h, i) => (
            <li key={i}>
              {h.date} · {h.name}
              {h.kind === "observance" ? " (temalı)" : ""}
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "decisions") {
    const items = (card.items as { kind: string; title: string; rationale: string | null }[]) ?? [];
    return (
      <div className="rounded-xl border border-border bg-surface p-3 text-xs">
        <p className="font-medium">Son Kararlar</p>
        <ul className="mt-1 space-y-1 text-muted">
          {items.slice(0, 6).map((d, i) => (
            <li key={i}>
              <span className="text-foreground/80">[{d.kind}]</span> {d.title}
              {d.rationale ? <span className="block pl-3">↳ {d.rationale}</span> : null}
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "approvals") {
    const items = (card.items as ApprovalItem[]) ?? [];
    const pendingIds = items.map((a) => a.id).filter((id) => !acted[id]);
    return (
      <div className="space-y-2">
        {pendingIds.length > 1 ? (
          <button
            type="button"
            onClick={() => onApproveAll(pendingIds)}
            className="rounded-md bg-success px-3 py-1.5 text-xs font-medium text-black"
          >
            Tümünü onayla ({pendingIds.length})
          </button>
        ) : null}
        {items.map((a) => (
          <div
            key={a.id}
            className="flex items-center gap-3 rounded-xl border border-border bg-surface p-2"
          >
            {a.media_id ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={mediaContentUrl(a.media_id)}
                alt="İçerik"
                className="h-16 w-12 rounded-md border border-border object-cover"
              />
            ) : null}
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm">{a.label ?? a.id.slice(0, 8)}</p>
              {acted[a.id] ? (
                <p className="text-xs text-success">{acted[a.id]}</p>
              ) : (
                <div className="mt-1 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => onApprove(a.id)}
                    className="rounded-md bg-success px-2.5 py-1 text-xs font-medium text-black"
                  >
                    Onayla
                  </button>
                  <button
                    type="button"
                    onClick={() => onRequestChanges(a.id)}
                    className="rounded-md border border-danger/50 px-2.5 py-1 text-xs text-danger"
                  >
                    Değişiklik iste
                  </button>
                  <button
                    type="button"
                    onClick={() => onReject(a.id)}
                    className="rounded-md border border-border px-2.5 py-1 text-xs text-muted"
                  >
                    Yayınlanmasın
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (card.type === "requests") {
    const items = (card.items as { title: string; kind: string; status: string }[]) ?? [];
    return (
      <div className="rounded-xl border border-border bg-surface p-3 text-xs">
        <p className="font-medium">İstekler</p>
        <ul className="mt-1 space-y-1 text-muted">
          {items.map((r, i) => (
            <li key={i}>
              {r.title} <span className="text-[10px] uppercase">({r.kind} · {r.status})</span>
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (card.type === "plan") {
    const items = (card.items as { title: string; rationale: string | null }[]) ?? [];
    return (
      <div className="rounded-xl border border-border bg-surface p-3 text-xs">
        <p className="font-medium">Plan önerisi</p>
        {card.diagnosis ? (
          <p className="mt-1 text-muted">{String(card.diagnosis)}</p>
        ) : null}
        <ul className="mt-1 space-y-1">
          {items.map((d, i) => (
            <li key={i}>
              {d.title}
              {d.rationale ? <span className="block pl-3 text-muted">↳ {d.rationale}</span> : null}
            </li>
          ))}
        </ul>
      </div>
    );
  }

  return null;
}
