import { Suspense } from "react";
import { connection } from "next/server";
import { MotionRenderButton } from "@/components/motion-render-button";
import { SceneControls } from "@/components/scene-controls";
import { StudioSidebar } from "@/components/studio-sidebar";
import { mediaContentUrl, serverGet } from "@/lib/api";

type Scene = {
  index: number;
  title: string;
  description: string;
  camera_movement: string;
  duration_seconds: number;
  on_screen_text: string;
  image_prompt: string;
  source?: string;
  asset_id?: string;
  request?: string;
};

type Storyboard = { title: string; summary: string; aspect_ratio: string; scenes: Scene[] };

type Video = {
  id: string;
  project_id: string;
  title: string;
  aspect_ratio: string;
  fps: number;
  duration_ms: number | null;
  timeline: { storyboard?: Storyboard };
  status: string;
  output_file_id: string | null;
  created_at: string;
};

function VideoCard({ video }: { video: Video }) {
  const story = video.timeline?.storyboard;
  const seconds = video.duration_ms ? Math.round(video.duration_ms / 1000) : 0;
  return (
    <article className="rounded-xl border border-border bg-surface p-5">
      <header className="mb-3 flex items-center justify-between">
        <div>
          <h2 className="font-medium">{video.title}</h2>
          <p className="text-xs text-muted">
            {video.aspect_ratio} · {video.fps} fps · {seconds} sn · {story?.scenes.length ?? 0} sahne
          </p>
        </div>
        <span className="rounded-full border border-border px-2 py-0.5 text-[11px] text-muted">
          {video.status}
        </span>
      </header>

      {story ? (
        <ol className="space-y-2">
          {story.scenes.map((scene) => (
            <li
              key={scene.index}
              className="rounded-lg border border-border bg-surface-2 p-3 text-sm"
            >
              <div className="flex gap-3">
                <span className="font-mono text-xs text-accent">{scene.index}</span>
                <div className="min-w-0">
                  <p className="font-medium">
                    {scene.on_screen_text || scene.title}
                    <span className="ml-2 text-xs text-muted">{scene.camera_movement}</span>
                    <span className="ml-2 text-xs text-muted">{scene.duration_seconds}s</span>
                  </p>
                  <p className="text-xs text-muted">{scene.description}</p>
                  <p className="mt-1 font-mono text-[11px] text-muted/70">{scene.image_prompt}</p>
                </div>
              </div>
              <SceneControls videoId={video.id} index={scene.index} scene={scene} />
            </li>
          ))}
        </ol>
      ) : (
        <p className="text-sm text-muted">Storyboard yok.</p>
      )}

      {video.output_file_id ? (
        <video
          controls
          src={mediaContentUrl(video.output_file_id)}
          className="mt-4 w-full rounded-lg border border-border"
        />
      ) : (
        <MotionRenderButton videoId={video.id} />
      )}
    </article>
  );
}

async function VideoList() {
  await connection();
  let videos: Video[] = [];
  try {
    videos = await serverGet<Video[]>("/api/v1/videos?limit=100");
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Videolar yüklenemedi. API çalışıyor mu?
      </p>
    );
  }
  if (videos.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
        Henüz storyboard yok. Bir projede kampanyadan &quot;Storyboard&quot; üret.
      </p>
    );
  }
  return (
    <div className="space-y-4">
      {videos.map((video) => (
        <VideoCard key={video.id} video={video} />
      ))}
    </div>
  );
}

export default function VideosPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/videos" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Videolar & Storyboard</h1>
          <p className="mt-1 text-sm text-muted">
            Tur verisinden üretilen sahne planları. Görsel/video üretimi sağlayıcı
            bağlandığında aynı sahnelere uygulanır.
          </p>
        </header>
        <Suspense fallback={<div className="h-40 animate-pulse rounded-xl bg-surface" />}>
          <VideoList />
        </Suspense>
      </main>
    </div>
  );
}
