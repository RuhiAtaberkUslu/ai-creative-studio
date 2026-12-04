"use client";

import { useState } from "react";
import { mediaContentUrl } from "@/lib/api";
import { api } from "@/lib/client-api";
import { waitForJob } from "@/lib/jobs";

type MediaItem = {
  id: string;
  category: string;
  origin: string;
  mime_type: string | null;
};

const SIZES = [
  { label: "Kare · 1024×1024", w: 1024, h: 1024 },
  { label: "Portre · 896×1152", w: 896, h: 1152 },
  { label: "Hikaye/Reels · 832×1216", w: 832, h: 1216 },
  { label: "Yatay · 1152×896", w: 1152, h: 896 },
];

export function ImageGenerator({
  projectId,
  initialMedia,
}: {
  projectId: string;
  initialMedia: MediaItem[];
}) {
  const [prompt, setPrompt] = useState("");
  const [negative, setNegative] = useState("");
  const [sizeIndex, setSizeIndex] = useState(0);
  const [count, setCount] = useState(1);
  const [media, setMedia] = useState<MediaItem[]>(initialMedia);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refreshMedia() {
    const response = await api.get<{ items: MediaItem[] }>(
      `/api/v1/media?project_id=${projectId}&origin=ai_generated&limit=24`,
    );
    setMedia(response.items);
  }

  async function generate() {
    if (!prompt.trim()) return;
    setBusy(true);
    setError(null);
    setProgress("Kuyruğa alındı");
    try {
      const size = SIZES[sizeIndex];
      const { job_id } = await api.post<{ job_id: string }>(
        `/api/v1/projects/${projectId}/images/generate`,
        {
          prompt: prompt.trim(),
          negative_prompt: negative.trim() || null,
          width: size.w,
          height: size.h,
          count,
        },
      );
      await waitForJob(job_id, (job) =>
        setProgress(`${job.stage ?? job.status} · ${job.progress}%`),
      );
      await refreshMedia();
      setProgress("Tamamlandı");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Görsel üretilemedi");
      setProgress(null);
    } finally {
      setBusy(false);
    }
  }

  const input =
    "rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm outline-none focus:border-accent";

  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <h2 className="mb-1 text-sm font-semibold uppercase tracking-wide text-muted">
        AI Görsel Üretimi
      </h2>
      <p className="mb-4 text-xs text-muted">
        Metin görselin içine basılmaz; başlık/fiyat/tarih ayrı katman olarak eklenir
        (şablon aşaması).
      </p>

      <div className="mb-4 space-y-2">
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          rows={3}
          placeholder="İngilizce betimleme önerilir. Örn: snowy Kars landscape with an old train, golden hour, cinematic, no text"
          className={`${input} w-full`}
        />
        <input
          value={negative}
          onChange={(e) => setNegative(e.target.value)}
          placeholder="İstenmeyenler (opsiyonel)"
          className={`${input} w-full`}
        />
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={sizeIndex}
            onChange={(e) => setSizeIndex(Number(e.target.value))}
            className={input}
          >
            {SIZES.map((size, index) => (
              <option key={size.label} value={index}>
                {size.label}
              </option>
            ))}
          </select>
          <select
            value={count}
            onChange={(e) => setCount(Number(e.target.value))}
            className={input}
          >
            {[1, 2, 3, 4].map((n) => (
              <option key={n} value={n}>
                {n} görsel
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={generate}
            disabled={busy || !prompt.trim()}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
          >
            {busy ? "Üretiliyor…" : "Görsel Üret"}
          </button>
          {progress ? <span className="text-xs text-accent">{progress}</span> : null}
        </div>
        {error ? <p className="text-sm text-danger">{error}</p> : null}
      </div>

      {media.length === 0 ? (
        <p className="text-sm text-muted">Bu proje için henüz AI görseli yok.</p>
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {media.map((item) => (
            <div
              key={item.id}
              className="overflow-hidden rounded-lg border border-border bg-surface-2"
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={mediaContentUrl(item.id)}
                alt="AI görseli"
                className="h-32 w-full object-cover"
              />
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
