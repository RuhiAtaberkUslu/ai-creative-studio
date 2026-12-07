"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { mediaContentUrl } from "@/lib/api";
import { api } from "@/lib/client-api";

type Job = { id: string; status: string; progress: number; stage: string | null; error: string | null; result: Record<string, unknown> | null };

export function BrandReferenceExtractor({ brandId }: { brandId: string }) {
  const router = useRouter();
  const [ids, setIds] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [palette, setPalette] = useState<string[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);

  async function upload(files: FileList | null) {
    if (!files || files.length === 0) return;
    setError(null);
    setBusy(true);
    try {
      const uploaded: string[] = [];
      for (const file of Array.from(files)) {
        const form = new FormData();
        form.append("file", file);
        form.append("origin", "uploaded");
        const res = await api.postForm<{ media_file: { id: string } }>(
          "/api/v1/media/upload",
          form,
        );
        uploaded.push(res.media_file.id);
      }
      setIds((prev) => [...prev, ...uploaded]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Yüklenemedi");
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function extract() {
    if (ids.length === 0) return;
    setBusy(true);
    setError(null);
    setPalette([]);
    setStatus("Kuyruğa alındı");
    try {
      const { job_id } = await api.post<{ job_id: string }>(
        `/api/v1/brands/${brandId}/references`,
        { media_ids: ids },
      );
      for (let i = 0; i < 300; i += 1) {
        const job = await api.get<Job>(`/api/v1/jobs/${job_id}`);
        setStatus(`${job.stage ?? job.status} · ${job.progress}%`);
        if (job.status === "succeeded") {
          const pal = (job.result?.palette as string[]) ?? [];
          setPalette(pal);
          setStatus("Kimlik çıkarıldı — marka rehberi güncellendi. Onayla/düzelt: Marka sesi.");
          router.refresh();
          break;
        }
        if (job.status === "failed") {
          setError(job.error ?? "Çıkarım başarısız");
          break;
        }
        await new Promise((r) => setTimeout(r, 3000));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Çıkarım başarısız");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
        Referans tasarımlar → marka kimliği
      </h2>
      <p className="mt-1 text-sm text-muted">
        Geçmiş ya da beğendiğin tasarımları yükle; AI hepsini inceler, marka kimliği
        (renk paleti, ton, yap/yapma) taslağı çıkarır.
      </p>

      <input
        ref={fileRef}
        type="file"
        accept="image/*"
        multiple
        onChange={(e) => upload(e.target.files)}
        className="mt-3 block text-sm"
      />

      {ids.length > 0 ? (
        <div className="mt-3 flex flex-wrap gap-2">
          {ids.map((mediaId) => (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              key={mediaId}
              src={mediaContentUrl(mediaId)}
              alt="referans"
              className="h-16 w-16 rounded-lg border border-border object-cover"
            />
          ))}
        </div>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={extract}
          disabled={busy || ids.length === 0}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
        >
          {busy ? "İnceleniyor…" : `Kimlik çıkar (${ids.length} görsel)`}
        </button>
        {status ? <span className="text-xs text-accent">{status}</span> : null}
        {error ? <span className="text-xs text-danger">{error}</span> : null}
      </div>

      {palette.length > 0 ? (
        <div className="mt-3 flex items-center gap-2">
          <span className="text-xs text-muted">Çıkarılan palet:</span>
          {palette.map((hex) => (
            <span
              key={hex}
              title={hex}
              className="h-6 w-6 rounded-full border border-border"
              style={{ backgroundColor: hex }}
            />
          ))}
        </div>
      ) : null}
    </section>
  );
}
