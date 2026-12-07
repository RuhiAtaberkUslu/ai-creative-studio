import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { connection } from "next/server";
import { MotionRenderButton } from "@/components/motion-render-button";
import { StudioSidebar } from "@/components/studio-sidebar";
import { ApiError, mediaContentUrl, serverGet } from "@/lib/api";

type Scene = {
  index: number;
  type?: string;
  title: string;
  on_screen_text: string;
  duration_seconds: number;
  camera_movement?: string;
};

type Video = {
  id: string;
  project_id: string;
  title: string;
  aspect_ratio: string;
  fps: number;
  duration_ms: number | null;
  status: string;
  output_file_id: string | null;
  created_at: string;
  timeline: { storyboard?: { scenes?: Scene[] } };
};

const STATUS: Record<string, { label: string; className: string }> = {
  draft: { label: "Taslak", className: "text-muted" },
  rendering: { label: "Render ediliyor", className: "text-warning" },
  ready: { label: "Hazır", className: "text-success" },
};

function VideoDetail({ id }: { id: string }) {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-xl bg-surface" />}>
      <Inner id={id} />
    </Suspense>
  );
}

async function Inner({ id }: { id: string }) {
  await connection();
  let video: Video;
  try {
    video = await serverGet<Video>(`/api/v1/videos/${id}`);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) notFound();
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Video yüklenemedi.
      </p>
    );
  }

  const scenes = video.timeline?.storyboard?.scenes ?? [];
  const status = STATUS[video.status] ?? { label: video.status, className: "text-muted" };

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <div className="overflow-hidden rounded-xl border border-border bg-surface">
          {video.output_file_id ? (
            <video
              src={mediaContentUrl(video.output_file_id)}
              controls
              className="w-full"
            />
          ) : (
            <div className="flex h-72 items-center justify-center text-sm text-muted">
              Henüz render edilmedi.
            </div>
          )}
        </div>

        <aside className="space-y-4">
          <div className="rounded-xl border border-border bg-surface p-4">
            <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">
              Bilgiler
            </h2>
            <div className="space-y-1 text-sm">
              <p><span className="text-muted">Başlık: </span>{video.title}</p>
              <p><span className="text-muted">Durum: </span><span className={status.className}>{status.label}</span></p>
              <p><span className="text-muted">Oran: </span>{video.aspect_ratio} · {video.fps} fps</p>
              <p><span className="text-muted">Sahne: </span>{scenes.length}</p>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-surface p-4">
            <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">
              Video oluştur
            </h2>
            <MotionRenderButton videoId={video.id} />
          </div>

          <Link
            href={`/projects/${video.project_id}`}
            className="block rounded-lg border border-border px-3 py-2 text-center text-sm hover:bg-surface-2"
          >
            Projeye git
          </Link>
        </aside>
      </div>

      {scenes.length > 0 ? (
        <section className="rounded-xl border border-border bg-surface p-5">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted">
            Storyboard sahneleri
          </h2>
          <ul className="space-y-2">
            {scenes.map((scene) => (
              <li
                key={scene.index}
                className="rounded-lg border border-border bg-surface-2 p-3 text-sm"
              >
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-accent">{scene.index}</span>
                  <span className="font-medium">{scene.on_screen_text || scene.title}</span>
                  {scene.type ? (
                    <span className="rounded-full border border-border px-2 py-0.5 text-[10px] text-muted">
                      {scene.type}
                    </span>
                  ) : null}
                  <span className="ml-auto text-xs text-muted">{scene.duration_seconds}s</span>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

export default async function VideoPage(props: PageProps<"/videos/[id]">) {
  const { id } = await props.params;
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/videos" />
      <main className="flex-1 p-8">
        <Link href="/videos" className="text-sm text-muted hover:underline">
          ← Videolar
        </Link>
        <h1 className="mt-2 mb-6 text-2xl font-semibold">Video</h1>
        <VideoDetail id={id} />
      </main>
    </div>
  );
}
