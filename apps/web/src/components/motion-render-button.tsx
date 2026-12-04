"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";
import { waitForJob } from "@/lib/jobs";

export function MotionRenderButton({ videoId }: { videoId: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function render() {
    setBusy(true);
    setError(null);
    setProgress("Kuyruğa alındı");
    try {
      const { job_id } = await api.post<{ job_id: string }>(
        `/api/v1/videos/${videoId}/render`,
        { generate_scenes: false },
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

  return (
    <div className="mt-3 flex items-center gap-3">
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
