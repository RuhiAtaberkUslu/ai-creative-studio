import { notFound } from "next/navigation";
import { Suspense } from "react";
import { connection } from "next/server";
import { CampaignManager, type Campaign } from "@/components/campaign-manager";
import { ImageGenerator } from "@/components/image-generator";
import { StudioSidebar } from "@/components/studio-sidebar";
import { TourManager, type Tour } from "@/components/tour-manager";
import { ApiError, serverGet } from "@/lib/api";

type Project = {
  id: string;
  name: string;
  project_type: string;
  status: string;
  description: string | null;
};

type Version = {
  id: string;
  version_no: number;
  change_note: string | null;
  created_at: string;
};

type MediaItem = {
  id: string;
  category: string;
  origin: string;
  mime_type: string | null;
};

function VersionHistory({ versions }: { versions: Version[] }) {
  if (versions.length === 0) {
    return <p className="text-sm text-muted">Sürüm kaydı yok.</p>;
  }
  return (
    <ul className="space-y-1 text-sm">
      {versions.map((version) => (
        <li key={version.id} className="flex items-center gap-3 text-muted">
          <span className="font-mono text-xs">v{version.version_no}</span>
          <span>{version.change_note ?? "—"}</span>
          <span className="ml-auto text-xs">
            {new Date(version.created_at).toLocaleString("tr-TR")}
          </span>
        </li>
      ))}
    </ul>
  );
}

async function ProjectDetail({ id }: { id: string }) {
  await connection();

  let project: Project;
  let tours: Tour[];
  let campaigns: Campaign[];
  let versions: Version[];
  let media: { items: MediaItem[] };

  try {
    [project, tours, campaigns, versions, media] = await Promise.all([
      serverGet<Project>(`/api/v1/projects/${id}`),
      serverGet<Tour[]>(`/api/v1/projects/${id}/tours`),
      serverGet<Campaign[]>(`/api/v1/projects/${id}/campaigns`),
      serverGet<Version[]>(`/api/v1/projects/${id}/versions`),
      serverGet<{ items: MediaItem[] }>(
        `/api/v1/media?project_id=${id}&origin=ai_generated&limit=24`,
      ),
    ]);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) notFound();
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Proje yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">{project.name}</h1>
        <p className="mt-1 text-sm text-muted">
          {project.project_type} · {project.status}
        </p>
        {project.description ? (
          <p className="mt-2 max-w-2xl text-sm text-muted">{project.description}</p>
        ) : null}
      </header>

      <TourManager projectId={project.id} tours={tours} />
      <CampaignManager
        projectId={project.id}
        campaigns={campaigns}
        tours={tours.map((t) => ({ id: t.id, name: t.name }))}
      />

      <ImageGenerator projectId={project.id} initialMedia={media.items} />

      <section className="rounded-xl border border-border bg-surface p-5">
        <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
          Sürüm Geçmişi
        </h2>
        <VersionHistory versions={versions} />
      </section>
    </div>
  );
}

export default async function ProjectPage(props: PageProps<"/projects/[id]">) {
  const { id } = await props.params;

  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/projects" />
      <main className="flex-1 p-8">
        <Suspense
          fallback={<div className="h-64 animate-pulse rounded-xl bg-surface" />}
        >
          <ProjectDetail id={id} />
        </Suspense>
      </main>
    </div>
  );
}
