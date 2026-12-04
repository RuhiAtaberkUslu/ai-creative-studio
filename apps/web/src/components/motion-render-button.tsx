"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/client-api";
import { waitForJob } from "@/lib/jobs";

type AudioOption = { id: string; origin: string };

export function MotionRenderButton({ videoId }: { videoId: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [music, setMusic] = useState("");
  const [audio, setAudio] = useState<AudioOption[]>([]);

  useEffect(() => {
    api
      .get<{ items: AudioOption[] }>("/api/v1/media?category=audio&limit=100")
      .then((res) => setAudio(res.items))
      .catch(() => setAudio([]));
  }, []);

  async function render() {
    setBusy(true);
    setError(null);
    setProgress("Kuyruğa alındı");
    try {
      const { job_id } = await api.post<{ job_id: string }>(
        `/api/v1/videos/${videoId}/render`,
        { generate_scenes: true, music_media_id: music || null },
      );
      await waitForJob(job_id, (job) =>
        setProgress(`${job.stage ?? job.status} · ${job.progress}%`),
      );
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Video oluşturulamadı");
    } finally {
      setBusy(false);
      setProgress(null);
    }
  }

  const input =
    "rounded-md border border-border bg-surface-2 px-2 py-1 text-xs outline-none";

  return (
    <div className="mt-3 flex flex-wrap items-center gap-3">
      <select value={music} onChange={(e) => setMusic(e.target.value)} className={input}>
        <option value="">Müzik yok</option>
        {audio.map((m) => (
          <option key={m.id} value={m.id}>
            {m.origin} · {m.id.slice(0, 6)}
          </option>
        ))}
      </select>
      <button
        type="button"
        onClick={render}
        disabled={busy}
        className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
      >
        {busy ? "Oluşturuluyor…" : "Videoyu Oluştur (MP4)"}
      </button>
      {progress ? <span className="text-xs text-accent">{progress}</span> : null}
      {error ? <span className="text-xs text-danger">{error}</span> : null}
    </div>
  );
}
