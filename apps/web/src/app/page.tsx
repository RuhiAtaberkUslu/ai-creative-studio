import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { Badge, Card, CardTitle, PageHeader, Row, Skeleton, Stat } from "@/components/ui";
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

const JOB_LABEL: Record<string, string> = {
  image_gen: "Görsel üretimi",
  motion_render: "Video render",
  storyboard: "Storyboard",
  brief: "Brief",
  oneclick: "Kampanya",
  brand_extract: "Marka çıkarımı",
};

async function DashboardData() {
  await connection();

  let summary: Summary | null = null;
  try {
    summary = await serverGet<Summary>("/api/v1/dashboard/summary");
  } catch {
    return (
      <Card className="text-sm text-danger">
        Panel verisi yüklenemedi. API çalışıyor mu?
      </Card>
    );
  }

  const c = summary.counts;
  const attention = c.pending_approvals + c.running_jobs;

  return (
    <div className="space-y-6">
      {/* 1) İlk bakış: dikkat gerektirenler ve bugünün işi */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat
          label="Onay bekleyen"
          value={c.pending_approvals}
          tone={c.pending_approvals > 0 ? "warning" : undefined}
          hint={c.pending_approvals > 0 ? "senin kararını bekliyor" : "her şey yolunda"}
        />
        <Stat label="Çalışan iş" value={c.running_jobs} hint="üretim kuyruğu" />
        <Stat label="Tasarım" value={c.designs} hint={`${c.images} görsel`} />
        <Stat label="Aktif tur" value={c.tours} hint={`${c.active_campaigns} kampanya`} />
      </div>

      {attention > 0 ? (
        <Card className="flex items-center justify-between gap-4 border-warning/30 bg-warning/5">
          <p className="text-sm">
            <span className="font-medium">
              {c.pending_approvals} onay{c.running_jobs > 0 ? ` ve ${c.running_jobs} çalışan iş` : ""}
            </span>{" "}
            var — Asistandan ilerleyişi sorabilir, onayları oradan verebilirsin.
          </p>
          <Link
            href="/chat"
            className="shrink-0 rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-accent-fg"
          >
            Asistana git
          </Link>
        </Card>
      ) : (
        <Card className="flex items-center justify-between gap-4">
          <p className="text-sm text-muted">
            Bekleyen onay yok; sistem sakin. Yeni haftanın planını Asistan ile çıkarabilirsin.
          </p>
          <Link
            href="/chat"
            className="shrink-0 rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-accent-fg"
          >
            Asistana git
          </Link>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        {/* 2) Şu an olan biten (geniş kolon) */}
        <Card className="lg:col-span-3">
          <CardTitle aside={<Link href="/projects" className="text-xs text-accent hover:underline">tümü</Link>}>
            Projeler
          </CardTitle>
          {summary.recent_projects.length === 0 ? (
            <p className="text-sm text-muted">Henüz proje yok. Kurulumdan başla.</p>
          ) : (
            <ul className="space-y-2">
              {summary.recent_projects.map((project) => (
                <li key={project.id}>
                  <Link href={`/projects/${project.id}`} className="block">
                    <Row className="transition-colors hover:border-accent/50">
                      <span className="min-w-0 flex-1 truncate">{project.name}</span>
                      <Badge tone={project.status === "active" ? "success" : "neutral"}>
                        {project.status === "active" ? "aktif" : project.status}
                      </Badge>
                    </Row>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* 3) üretim hattı */}
        <Card className="lg:col-span-2">
          <CardTitle>Üretim hattı</CardTitle>
          {summary.running_jobs.length === 0 ? (
            <p className="text-sm text-muted">Şu anda çalışan iş yok.</p>
          ) : (
            <ul className="space-y-2.5">
              {summary.running_jobs.map((job) => (
                <li key={job.id}>
                  <Row className="flex-col items-stretch gap-1.5">
                    <div className="flex w-full items-center justify-between gap-2">
                      <span className="text-sm">{JOB_LABEL[job.job_type] ?? job.job_type}</span>
                      <span className="text-[11px] tabular-nums text-muted">{job.progress}%</span>
                    </div>
                    <div className="h-1 w-full overflow-hidden rounded-full bg-background">
                      <div
                        className="h-full rounded-full bg-accent transition-all"
                        style={{ width: `${job.progress}%` }}
                      />
                    </div>
                  </Row>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* 4) son çıktılar */}
        <Card className="lg:col-span-5">
          <CardTitle aside={<Link href="/media" className="text-xs text-accent hover:underline">kitaplık</Link>}>
            Son çıktılar
          </CardTitle>
          {summary.recent_media.length === 0 ? (
            <p className="text-sm text-muted">Henüz medya yok.</p>
          ) : (
            <div className="grid grid-cols-3 gap-3 sm:grid-cols-6 lg:grid-cols-10">
              {summary.recent_media.map((media) => (
                <div key={media.id} className="overflow-hidden rounded-xl border border-border">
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
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Panel"
          subtitle="Sistemin canlı durumu — tüm sayılar gerçek kayıtlardan."
        />
        <Suspense
          fallback={
            <div className="space-y-6">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-20" />
                ))}
              </div>
              <Skeleton className="h-16" />
              <div className="grid gap-6 lg:grid-cols-5">
                <Skeleton className="h-48 lg:col-span-3" />
                <Skeleton className="h-48 lg:col-span-2" />
              </div>
            </div>
          }
        >
          <DashboardData />
        </Suspense>
      </main>
    </div>
  );
}
