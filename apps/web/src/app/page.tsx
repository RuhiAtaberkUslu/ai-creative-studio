import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { HealthPanel } from "@/components/health-panel";
import { ProviderStatusCard } from "@/components/provider-status";
import { StudioSidebar } from "@/components/studio-sidebar";
import { mediaContentUrl, serverGet } from "@/lib/api";

type Summary = {
  counts: {
    brands: number;
    projects: number;
    active_projects: number;
    tours: number;
    campaigns: number;
    active_campaigns: number;
    designs: number;
    pending_approvals: number;
    media_files: number;
    images: number;
    running_jobs: number;
  };
  recent_projects: {
    id: string;
    name: string;
    project_type: string;
    status: string;
  }[];
  recent_media: {
    id: string;
    category: string;
    origin: string;
    mime_type: string | null;
  }[];
  running_jobs: {
    id: string;
    job_type: string;
    status: string;
    progress: number;
    stage: string | null;
  }[];
};

function StatCard({ label, value, hint }: { label: string; value: number; hint?: string }) {
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-2 text-2xl font-semibold">{value}</p>
      {hint ? <p className="mt-1 text-xs text-muted">{hint}</p> : null}
    </div>
  );
}

async function DashboardData() {
  await connection();

  let summary: Summary | null = null;
  try {
    summary = await serverGet<Summary>("/api/v1/dashboard/summary");
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Dashboard verisi yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  const c = summary.counts;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Markalar" value={c.brands} />
        <StatCard label="Projeler" value={c.projects} hint={`${c.active_projects} aktif`} />
        <StatCard label="Turlar" value={c.tours} />
        <StatCard
          label="Kampanyalar"
          value={c.campaigns}
          hint={`${c.active_campaigns} üretim/inceleme`}
        />
        <StatCard label="Tasarımlar" value={c.designs} />
        <StatCard label="Bekleyen onay" value={c.pending_approvals} />
        <StatCard label="Medya dosyası" value={c.media_files} hint={`${c.images} görsel`} />
        <StatCard label="Aktif iş" value={c.running_jobs} hint="kuyruk/çalışıyor" />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-border bg-surface p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
              Son Projeler
            </h2>
            <Link href="/projects" className="text-xs text-accent hover:underline">
              tümü
            </Link>
          </div>
          {summary.recent_projects.length === 0 ? (
            <p className="text-sm text-muted">Henüz proje yok.</p>
          ) : (
            <ul className="space-y-2">
              {summary.recent_projects.map((project) => (
                <li key={project.id}>
                  <Link
                    href={`/projects/${project.id}`}
                    className="flex items-center justify-between rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm hover:border-accent/60"
                  >
                    <span className="truncate">{project.name}</span>
                    <span className="text-xs text-muted">{project.status}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-xl border border-border bg-surface p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
            Aktif İşler
          </h2>
          {summary.running_jobs.length === 0 ? (
            <p className="text-sm text-muted">Şu anda çalışan iş yok.</p>
          ) : (
            <ul className="space-y-2">
              {summary.running_jobs.map((job) => (
                <li
                  key={job.id}
                  className="rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm"
                >
                  <div className="flex items-center justify-between">
                    <span>{job.job_type}</span>
                    <span className="text-xs text-muted">
                      {job.stage ?? job.status} · {job.progress}%
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-background">
                    <div
                      className="h-full bg-accent"
                      style={{ width: `${job.progress}%` }}
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-xl border border-border bg-surface p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
            Son Medya
          </h2>
          {summary.recent_media.length === 0 ? (
            <p className="text-sm text-muted">Henüz medya yok.</p>
          ) : (
            <div className="grid grid-cols-3 gap-3">
              {summary.recent_media.map((media) => (
                <div
                  key={media.id}
                  className="overflow-hidden rounded-lg border border-border bg-surface-2"
                >
                  <div className="flex h-20 items-center justify-center bg-background">
                    {media.mime_type?.startsWith("image/") ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={mediaContentUrl(media.id)}
                        alt={media.category}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <span className="text-[11px] text-muted">{media.category}</span>
                    )}
                  </div>
                  <p className="px-2 py-1 text-[10px] text-muted">{media.origin}</p>
                </div>
              ))}
            </div>
          )}
        </section>

        <Suspense fallback={null}>
          <HealthPanel />
        </Suspense>

        <Suspense fallback={null}>
          <ProviderStatusCard />
        </Suspense>
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/" />
      <main className="flex-1 p-8">
        <header className="mb-8 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold">Dashboard</h1>
            <p className="mt-1 text-sm text-muted">
              Sistemin canlı durumu. Tüm veriler gerçek kayıtlardan gelir.
            </p>
          </div>
          <Link
            href="/projects"
            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg"
          >
            + Hızlı Proje
          </Link>
        </header>

        <Suspense
          fallback={
            <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
              {Array.from({ length: 8 }).map((_, i) => (
                <div key={i} className="h-24 animate-pulse rounded-xl bg-surface" />
              ))}
            </div>
          }
        >
          <DashboardData />
        </Suspense>
      </main>
    </div>
  );
}
