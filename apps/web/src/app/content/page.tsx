import { Suspense } from "react";
import { connection } from "next/server";
import { AgentPanel } from "@/components/agent-panel";
import { StudioSidebar } from "@/components/studio-sidebar";
import { serverGet } from "@/lib/api";

type AgentRun = {
  id: string;
  status: string;
  goal: string | null;
  created_at: string;
  plan: { summary?: string; tasks?: unknown[] };
};

const STATUS: Record<string, { label: string; className: string }> = {
  planning: { label: "Planlanıyor", className: "text-warning" },
  planned: { label: "Plan hazır", className: "text-accent" },
  running: { label: "İcra ediliyor", className: "text-warning" },
  waiting_approval: { label: "Onay bekliyor", className: "text-success" },
  done: { label: "Tamamlandı", className: "text-muted" },
  failed: { label: "Hata", className: "text-danger" },
};

async function RecentRuns() {
  await connection();
  let runs: AgentRun[] = [];
  try {
    runs = await serverGet<AgentRun[]>("/api/v1/agent/runs");
  } catch {
    return null;
  }
  if (runs.length === 0) return null;

  return (
    <section className="mt-8">
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted">
        Son Çalışmalar
      </h2>
      <ul className="space-y-2">
        {runs.slice(0, 8).map((r) => {
          const s = STATUS[r.status] ?? { label: r.status, className: "text-muted" };
          const taskCount = r.plan?.tasks?.length ?? 0;
          return (
            <li
              key={r.id}
              className="flex items-center justify-between rounded-lg border border-border bg-surface px-3 py-2 text-sm"
            >
              <span className="truncate text-muted">{r.goal ?? "İçerik çalışması"}</span>
              <span className="flex items-center gap-3 text-xs">
                {taskCount > 0 ? <span className="text-muted">{taskCount} görev</span> : null}
                <span className={s.className}>{s.label}</span>
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default function ContentPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/content" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">İçerik Stüdyosu</h1>
          <p className="mt-1 text-sm text-muted">
            Hedefini yaz; sistem planı çıkarır, sen onaylarsan taslakları üretir.
            Hiçbir içerik onay olmadan yayımlanmaz.
          </p>
        </header>

        <AgentPanel />

        <Suspense fallback={<div className="mt-8 h-24 animate-pulse rounded-xl bg-surface" />}>
          <RecentRuns />
        </Suspense>
      </main>
    </div>
  );
}
