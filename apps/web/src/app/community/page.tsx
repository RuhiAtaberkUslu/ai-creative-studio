"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/client-api";
import { Badge, Card, PageHeader, statusTone } from "@/components/ui";
import { StudioSidebar } from "@/components/studio-sidebar";

type Project = { id: string; name: string };
type Item = {
  id: string;
  kind: string;
  platform: string;
  author: string | null;
  text: string;
  status: string;
  draft_reply: string | null;
  created_at: string;
};

const STATUS_LABEL: Record<string, string> = {
  new: "Yeni",
  drafted: "Taslak",
  approved: "Onaylı",
  sent: "Gönderildi",
  ignored: "Yok sayıldı",
};

export default function CommunityPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [items, setItems] = useState<Item[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<Project[]>("/api/v1/projects?limit=50")
      .then((l) => {
        setProjects(l);
        if (l[0]) setProjectId(l[0].id);
      })
      .catch(() => setProjects([]));
  }, []);

  const load = useCallback(async (pid: string) => {
    try {
      setItems(await api.get<Item[]>(`/api/v1/community?project_id=${pid}`));
    } catch {
      setItems([]);
    }
  }, []);

  useEffect(() => {
    if (!projectId) return;
    let active = true;
    (async () => {
      try {
        const list = await api.get<Item[]>(`/api/v1/community?project_id=${projectId}`);
        if (active) setItems(list);
      } catch {
        if (active) setItems([]);
      }
    })();
    return () => {
      active = false;
    };
  }, [projectId]);

  async function sync() {
    if (!projectId) return;
    setBusy("sync");
    setMessage(null);
    try {
      const r = await api.post<{ comments: number; dms: number }>(
        `/api/v1/community/sync?project_id=${projectId}`,
      );
      setMessage(`${r.comments} yeni yorum, ${r.dms} yeni DM.`);
      await load(projectId);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Çekilemedi");
    } finally {
      setBusy(null);
    }
  }

  async function draft(id: string) {
    setBusy(id);
    try {
      const r = await api.post<Item>(`/api/v1/community/${id}/draft`);
      setItems((l) => l.map((x) => (x.id === id ? r : x)));
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Taslak yazılamadı");
    } finally {
      setBusy(null);
    }
  }

  async function setStatus(id: string, status: string) {
    setBusy(id);
    try {
      const r = await api.patch<Item>(`/api/v1/community/${id}`, { status });
      setItems((l) => l.map((x) => (x.id === id ? r : x)));
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "İşlem başarısız");
    } finally {
      setBusy(null);
    }
  }

  async function saveDraft(id: string, text: string) {
    try {
      const r = await api.patch<Item>(`/api/v1/community/${id}/draft-text`, { text });
      setItems((l) => l.map((x) => (x.id === id ? r : x)));
    } catch {
      /* yoksay */
    }
  }

  async function send(id: string) {
    setBusy(id);
    try {
      const r = await api.post<Item>(`/api/v1/community/${id}/send`);
      setItems((l) => l.map((x) => (x.id === id ? r : x)));
      setMessage("Gönderildi.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Gönderilemedi");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/community" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Topluluk"
          subtitle="Yorum ve DM'ler — AI taslak yazar, sen düzenleyip onaylar, gönderirsin."
          action={
            <div className="flex items-center gap-3">
              <select
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                className="max-w-[10rem] truncate rounded-lg border border-border bg-surface-2 px-2.5 py-2 text-xs outline-none focus:border-accent"
                aria-label="Proje"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => void sync()}
                disabled={busy === "sync" || !projectId}
                className="rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-accent-fg disabled:opacity-40"
              >
                {busy === "sync" ? "Çekiliyor…" : "Yenile"}
              </button>
            </div>
          }
        />
        {message ? <p className="mb-4 text-sm text-muted">{message}</p> : null}

        {items.length === 0 ? (
          <Card className="border-dashed text-sm text-muted">
            Kayıt yok — Yenile ile yorumları ve DMleri çek.
          </Card>
        ) : (
          <div className="space-y-3">
            {items.map((it) => (
              <Card key={it.id}>
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-[11px] uppercase tracking-wide text-accent">
                    {it.kind === "comment" ? "Yorum" : "DM"} · {it.author ?? "—"}
                  </span>
                  <Badge tone={statusTone(it.status)}>
                    {STATUS_LABEL[it.status] ?? it.status}
                  </Badge>
                </div>
                <p className="mt-1 text-sm">{it.text}</p>

                {it.draft_reply ? (
                  <textarea
                    defaultValue={it.draft_reply}
                    onBlur={(e) => void saveDraft(it.id, e.target.value)}
                    rows={2}
                    className="mt-3 w-full resize-none rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm outline-none focus:border-accent"
                  />
                ) : null}

                <div className="mt-3 flex flex-wrap gap-2">
                  {!it.draft_reply ? (
                    <button
                      type="button"
                      onClick={() => void draft(it.id)}
                      disabled={busy === it.id}
                      className="rounded-lg border border-border px-3 py-1.5 text-xs hover:border-accent/50 disabled:opacity-40"
                    >
                      AI taslak yaz
                    </button>
                  ) : null}
                  {it.draft_reply && it.status !== "approved" && it.status !== "sent" ? (
                    <button
                      type="button"
                      onClick={() => void setStatus(it.id, "approved")}
                      disabled={busy === it.id}
                      className="rounded-lg bg-success px-3 py-1.5 text-xs font-medium text-black disabled:opacity-40"
                    >
                      Onayla
                    </button>
                  ) : null}
                  {it.status === "approved" ? (
                    <button
                      type="button"
                      onClick={() => void send(it.id)}
                      disabled={busy === it.id}
                      className="rounded-lg bg-accent px-3 py-1.5 text-xs font-medium text-accent-fg disabled:opacity-40"
                    >
                      Gönder
                    </button>
                  ) : null}
                  {it.status !== "sent" && it.status !== "ignored" ? (
                    <button
                      type="button"
                      onClick={() => void setStatus(it.id, "ignored")}
                      disabled={busy === it.id}
                      className="rounded-lg border border-border px-3 py-1.5 text-xs text-muted disabled:opacity-40"
                    >
                      Yok say
                    </button>
                  ) : null}
                </div>
              </Card>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
