"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/client-api";

type Project = { id: string; name: string };
type Strategy = {
  id: string;
  autonomy: string;
  goals: unknown[];
  pillars: unknown[];
  cadence: { per_week?: Record<string, number> } & Record<string, unknown>;
  kpis: Record<string, unknown>;
  weights: Record<string, unknown>;
  notes: string | null;
};
type Decision = {
  id: string;
  kind: string;
  title: string;
  rationale: string | null;
  status: string;
  priority: number;
  signals: {
    published?: number;
    total_interactions?: number;
    calendar_empty_days?: number;
    insights?: string[];
  };
  run_id: string | null;
  created_at: string;
};

const KIND: Record<string, { label: string; className: string }> = {
  plan: { label: "Plan", className: "text-accent" },
  create: { label: "İçerik", className: "text-success" },
  schedule: { label: "Zamanlama", className: "text-accent" },
  evaluate: { label: "Değerlendirme", className: "text-warning" },
  learn: { label: "Öğrenme", className: "text-warning" },
  skip: { label: "Atla", className: "text-muted" },
};

const AUTONOMY: { value: string; label: string }[] = [
  { value: "L0", label: "L0 · Sadece öner" },
  { value: "L1", label: "L1 · Otomatik üret → onay" },
  { value: "L2", label: "L2 · Otomatik zamanla (yayın kapılı)" },
];

export function ControlRoom() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [strategy, setStrategy] = useState<Strategy | null>(null);
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<Project[]>("/api/v1/projects?limit=50")
      .then((list) => {
        setProjects(list);
        if (list[0]) setProjectId(list[0].id);
      })
      .catch(() => setProjects([]));
  }, []);

  const load = useCallback(async (pid: string) => {
    if (!pid) return;
    try {
      const [s, d] = await Promise.all([
        api.get<Strategy>(`/api/v1/strategy?project_id=${pid}`),
        api.get<Decision[]>(`/api/v1/agent/decisions?project_id=${pid}&limit=50`),
      ]);
      setStrategy(s);
      setDecisions(d);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Yüklenemedi");
    }
  }, []);

  useEffect(() => {
    if (!projectId) return;
    let active = true;
    (async () => {
      try {
        const [s, d] = await Promise.all([
          api.get<Strategy>(`/api/v1/strategy?project_id=${projectId}`),
          api.get<Decision[]>(`/api/v1/agent/decisions?project_id=${projectId}&limit=50`),
        ]);
        if (!active) return;
        setStrategy(s);
        setDecisions(d);
        setError(null);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Yüklenemedi");
      }
    })();
    return () => {
      active = false;
    };
  }, [projectId]);

  async function setAutonomy(value: string) {
    setBusy(true);
    setError(null);
    try {
      const s = await api.put<Strategy>(
        `/api/v1/strategy?project_id=${projectId}`,
        { autonomy: value },
      );
      setStrategy(s);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kaydedilemedi");
    } finally {
      setBusy(false);
    }
  }

  async function think() {
    setBusy(true);
    setError(null);
    try {
      const run = await api.post<{ id: string }>("/api/v1/agent/runs", {
        project_id: projectId,
        goal: "Bu hafta için içerik planı",
      });
      for (let i = 0; i < 200; i += 1) {
        const r = await api.get<{ status: string }>(`/api/v1/agent/runs/${run.id}`);
        if (!["planning", "running"].includes(r.status)) break;
        await new Promise((x) => setTimeout(x, 3000));
      }
      await load(projectId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ajan çalıştırılamadı");
    } finally {
      setBusy(false);
    }
  }

  async function direct() {
    setBusy(true);
    setError(null);
    try {
      const run = await api.post<{ id: string }>("/api/v1/agent/direct", {
        project_id: projectId,
        goal: "Bu hafta için içerik planı",
      });
      for (let i = 0; i < 400; i += 1) {
        const r = await api.get<{ status: string }>(`/api/v1/agent/runs/${run.id}`);
        if (!["planning", "running"].includes(r.status)) break;
        await new Promise((x) => setTimeout(x, 3000));
      }
      await load(projectId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Direktör çalıştırılamadı");
    } finally {
      setBusy(false);
    }
  }

  const input =
    "rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm outline-none focus:border-accent";
  const cadence = strategy?.cadence?.per_week ?? {};

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-border bg-surface p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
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
            <span className="text-xs text-muted">Otonomi:</span>
            <select
              value={strategy?.autonomy ?? "L0"}
              onChange={(e) => setAutonomy(e.target.value)}
              disabled={busy || !strategy}
              className={input}
            >
              {AUTONOMY.map((a) => (
                <option key={a.value} value={a.value}>
                  {a.label}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={think}
              disabled={busy || !projectId}
              className="rounded-lg border border-border px-4 py-2 text-sm font-medium disabled:opacity-50"
            >
              {busy ? "…" : "Ajanı çalıştır (sadece plan)"}
            </button>
            <button
              type="button"
              onClick={direct}
              disabled={busy || !projectId}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
            >
              {busy ? "Direktör çalışıyor…" : "Direktör turu (plan + icra)"}
            </button>
          </div>
        </div>
        {projects.length === 0 ? (
          <p className="mt-3 text-sm text-muted">Önce bir proje/tur oluştur.</p>
        ) : null}
        {error ? <p className="mt-2 text-sm text-danger">{error}</p> : null}

        {Object.keys(cadence).length > 0 ? (
          <p className="mt-3 text-xs text-muted">
            Haftalık kadans:{" "}
            {Object.entries(cadence)
              .map(([k, v]) => `${k} ${v}`)
              .join(" · ")}
          </p>
        ) : null}
      </section>

      <section className="rounded-xl border border-border bg-surface p-5">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
          Karar Günlüğü ({decisions.length})
        </h2>
        <p className="mt-1 text-xs text-muted">
          Ajanın verdiği her karar, <strong>gerekçesiyle</strong> ve baktığı sinyallerle.
        </p>
        {decisions.length === 0 ? (
          <p className="mt-4 rounded-lg border border-dashed border-border p-6 text-center text-sm text-muted">
            Henüz karar yok. &quot;Ajanı çalıştır&quot; ile ajanı düşündür.
          </p>
        ) : (
          <ul className="mt-4 space-y-2">
            {decisions.map((d) => {
              const kind = KIND[d.kind] ?? { label: d.kind, className: "text-muted" };
              return (
                <li key={d.id} className="rounded-lg border border-border bg-surface-2 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium">
                      <span className={`mr-2 text-xs ${kind.className}`}>[{kind.label}]</span>
                      {d.title}
                    </span>
                    <span className="shrink-0 text-[11px] text-muted">
                      {new Date(d.created_at).toLocaleString("tr-TR")}
                    </span>
                  </div>
                  {d.rationale ? (
                    <p className="mt-1 text-sm text-foreground/80">↳ {d.rationale}</p>
                  ) : null}
                  <p className="mt-1 text-[11px] text-muted">
                    {typeof d.signals?.published === "number"
                      ? `Yayın: ${d.signals.published} · etkileşim: ${d.signals.total_interactions ?? 0} · `
                      : ""}
                    {typeof d.signals?.calendar_empty_days === "number"
                      ? `boş gün: ${d.signals.calendar_empty_days}`
                      : ""}
                  </p>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
