import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { ProjectCreateForm } from "@/components/project-create-form";
import { StudioSidebar } from "@/components/studio-sidebar";
import { serverGet } from "@/lib/api";

type Project = {
  id: string;
  name: string;
  project_type: string;
  status: string;
  description: string | null;
  created_at: string;
};

const STATUS_LABEL: Record<string, string> = {
  draft: "Taslak",
  active: "Aktif",
  archived: "Arşiv",
};

const TYPE_LABEL: Record<string, string> = {
  campaign: "Kampanya",
  catalog: "Katalog",
  video: "Video",
  single: "Tekil",
};

async function ProjectList() {
  await connection();
  let projects: Project[] = [];
  let error = false;
  try {
    projects = await serverGet<Project[]>("/api/v1/projects");
  } catch {
    error = true;
  }

  if (error) {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Projeler yüklenemedi. API çalışıyor mu?
      </p>
    );
  }
  if (projects.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
        Henüz proje yok. Yukarıdan ilk projeni oluştur.
      </p>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
      {projects.map((project) => (
        <Link
          key={project.id}
          href={`/projects/${project.id}`}
          className="rounded-xl border border-border bg-surface p-4 transition-colors hover:border-accent/60"
        >
          <div className="flex items-center justify-between">
            <span className="rounded-full border border-border px-2 py-0.5 text-[11px] text-muted">
              {TYPE_LABEL[project.project_type] ?? project.project_type}
            </span>
            <span
              className={
                project.status === "active" ? "text-xs text-success" : "text-xs text-muted"
              }
            >
              {STATUS_LABEL[project.status] ?? project.status}
            </span>
          </div>
          <p className="mt-3 truncate font-medium">{project.name}</p>
          {project.description ? (
            <p className="mt-1 line-clamp-2 text-xs text-muted">{project.description}</p>
          ) : null}
        </Link>
      ))}
    </div>
  );
}

export default function ProjectsPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/projects" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Projeler & Turlar</h1>
          <p className="mt-1 text-sm text-muted">
            Tur bilgileri burada girilir ve AI tarafından asla değiştirilmez.
          </p>
        </header>

        <div className="mb-8 max-w-3xl">
          <ProjectCreateForm />
        </div>

        <Suspense
          fallback={
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-24 animate-pulse rounded-xl bg-surface" />
              ))}
            </div>
          }
        >
          <ProjectList />
        </Suspense>
      </main>
    </div>
  );
}
