"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/client-api";

type Project = { id: string; name: string };
type PlanTask = {
  kind: string;
  format?: string | null;
  scheduled_for?: string | null;
  note?: string | null;
  tour_id?: string | null;
};
type AgentRun = {
  id: string;
  status: string;
  goal: string | null;
  plan: { summary?: string; tasks?: PlanTask[] };
  steps: { step?: string; results?: Record<string, unknown>[] }[];
  error: string | null;
  created_at: string;
};

const KIND_LABEL: Record<string, string> = {
  poster: "Gönderi",
  story: "Story",
  reel: "Reels",
  caption: "Metin",
  ad: "Reklam",
};
const STATUS_LABEL: Record<string, string> = {
  planning: "Planlanıyor…",
  planned: "Plan hazır",
  running: "İcra ediliyor…",
  waiting_approval: "Onay bekliyor",
  done: "Tamamlandı",
  failed: "Hata",
};

const OPEN = new Set(["planning", "running"]);

export function AgentPanel() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [goal, setGoal] = useState("Bu hafta için içerik planı");
  const [run, setRun] = useState<AgentRun | null>(null);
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

  const poll = useCallback(async (id: string): Promise<AgentRun> => {
    for (let i = 0; i < 200; i += 1) {
      const current = await api.get<AgentRun>(`/api/v1/agent/runs/${id}`);
      setRun(current);
      if (!OPEN.has(current.status)) return current;
      await new Promise((r) => setTimeout(r, 3000));
    }
    return api.get<AgentRun>(`/api/v1/agent/runs/${id}`);
  }, []);

  async function act(kind: "plan" | "execute") {
    setBusy(true);
    setError(null);
    try {
      if (kind === "plan") {
        const created = await api.post<AgentRun>("/api/v1/agent/runs", {
          project_id: projectId,
          goal,
        });
        setRun(created);
        await poll(created.id);
      } else if (run) {
        await api.post(`/api/v1/agent/runs/${run.id}/execute`);
        await poll(run.id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "İşlem başarısız");
    } finally {
      setBusy(false);
    }
  }

  const input =
    "rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm outline-none focus:border-accent";
  const tasks = run?.plan?.tasks ?? [];
  const executeStep = run?.steps?.find((s) => s.step === "execute");
  const results = (executeStep?.results ?? []) as Record<string, unknown>[];
  const producedCount = results.filter((r) => r.approval_id).length;

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-border bg-surface p-5">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
          1. Ne üretmek istiyorsun?
        </h2>
        <div className="mt-3 grid gap-3 md:grid-cols-[1fr_2fr_auto]">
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
          <input
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
            placeholder="Örn. Bu hafta 4 içerik planla"
            className={input}
          />
          <button
            type="button"
            onClick={() => act("plan")}
            disabled={busy || !projectId}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
          >
            {busy && run?.status === "planning" ? "Planlanıyor…" : "Planla"}
          </button>
        </div>
        {projects.length === 0 ? (
          <p className="mt-3 text-sm text-muted">
            Önce bir proje/tur oluştur:{" "}
            <Link href="/projects" className="text-accent hover:underline">
              Projeler &amp; Turlar
            </Link>
          </p>
        ) : null}
        {error ? <p className="mt-2 text-sm text-danger">{error}</p> : null}
      </section>

      {run ? (
        <section className="rounded-xl border border-border bg-surface p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
              2. Plan
            </h2>
            <span className="text-xs text-muted">{STATUS_LABEL[run.status] ?? run.status}</span>
          </div>

          {run.status === "failed" ? (
            <p className="mt-3 text-sm text-danger">
              {run.error ?? "Plan oluşturulamadı."}
            </p>
          ) : null}

          {run.plan?.summary ? (
            <p className="mt-3 text-sm text-muted">{run.plan.summary}</p>
          ) : null}

          {tasks.length > 0 ? (
            <ul className="mt-3 grid gap-2 md:grid-cols-2">
              {tasks.map((t, i) => (
                <li key={i} className="rounded-lg border border-border bg-surface-2 p-3 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{KIND_LABEL[t.kind] ?? t.kind}</span>
                    <span className="text-xs text-muted">
                      {t.format ?? ""} {t.scheduled_for ?? ""}
                    </span>
                  </div>
                  {t.note ? <p className="mt-1 text-xs text-muted">{t.note}</p> : null}
                </li>
              ))}
            </ul>
          ) : null}

          {run.status === "planned" ? (
            <button
              type="button"
              onClick={() => act("execute")}
              disabled={busy}
              className="mt-4 rounded-lg bg-success px-4 py-2 text-sm font-medium text-black disabled:opacity-50"
            >
              {busy ? "İcra ediliyor…" : "İcra et (taslak üret → onaya gönder)"}
            </button>
          ) : null}

          {results.length > 0 ? (
            <div className="mt-4 space-y-2">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">
                3. Sonuç
              </h3>
              <p className="text-sm">
                {producedCount > 0
                  ? `${producedCount} içerik üretildi ve onaya gönderildi. Yayınlanmadı.`
                  : "Onaya gönderilen içerik yok."}
                {producedCount > 0 ? (
                  <>
                    {" "}
                    <Link href="/approvals" className="text-accent hover:underline">
                      Onaylara git →
                    </Link>
                  </>
                ) : null}
              </p>
              <ul className="space-y-1 text-xs text-muted">
                {results.map((r, i) => (
                  <li key={i}>
                    {r.kind as string}:{" "}
                    {r.approval_id
                      ? r.video_id
                        ? "Reels videosu hazır (onayda)"
                        : `taslak hazır (QC: ${r.qc ?? "-"})`
                      : r.caption
                        ? "metin hazır"
                        : r.skipped
                          ? `atlandı (${r.reason ?? ""})`
                          : `hata: ${r.error ?? "bilinmiyor"}`}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
