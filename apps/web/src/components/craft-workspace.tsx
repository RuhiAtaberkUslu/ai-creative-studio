"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { mediaContentUrl } from "@/lib/api";
import { api } from "@/lib/client-api";

type Props = {
  appName: string;
  src: string;
  returnHref: string;
  returnLabel: string;
  sourceAssetId?: string;
  sourceLabel?: string;
};

/**
 * Crafting Apps çalışma alanı — pipeline'a ait bir adım gibi davranır:
 * bir varlığı düzenlemek için açılır, çıktısı aynı kütüphaneye sürüm olarak döner.
 */
export function CraftWorkspace({
  appName,
  src,
  returnHref,
  returnLabel,
  sourceAssetId,
  sourceLabel,
}: Props) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function onImport(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("origin", "uploaded");
      await api.postForm(`/api/v1/media/upload`, form);
      setSaved(true);
      event.target.value = "";
    } catch (err) {
      setError(err instanceof Error ? err.message : "İçe alınamadı");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex h-screen flex-col bg-background">
      <header className="flex h-12 shrink-0 items-center justify-between gap-4 border-b border-border bg-surface px-4">
        <div className="flex min-w-0 items-center gap-3 text-sm">
          <Link href={returnHref} className="text-muted hover:text-foreground">
            ← {returnLabel}
          </Link>
          <span className="truncate font-medium">{appName}</span>
          {sourceLabel ? (
            <span className="hidden truncate text-xs text-muted sm:inline">
              · {sourceLabel}
            </span>
          ) : null}
        </div>

        <div className="flex items-center gap-3">
          {sourceAssetId ? (
            <a
              href={mediaContentUrl(sourceAssetId)}
              download
              className="rounded-md border border-border px-3 py-1.5 text-xs hover:bg-surface-2"
            >
              1) Kaynağı indir
            </a>
          ) : null}

          {saved ? (
            <button
              type="button"
              onClick={() => router.push("/media")}
              className="rounded-md bg-success px-3 py-1.5 text-xs font-medium text-black"
            >
              Kütüphaneye git →
            </button>
          ) : (
            <label className="cursor-pointer rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-accent-fg">
              {busy ? "Kaydediliyor…" : "2) Sonucu içe al ve kaydet"}
              <input type="file" className="hidden" onChange={onImport} />
            </label>
          )}
          {error ? <span className="text-xs text-danger">{error}</span> : null}
        </div>
      </header>

      <iframe
        src={src}
        title={appName}
        className="w-full flex-1 border-0 bg-white"
        allow="fullscreen; clipboard-read; clipboard-write"
        allowFullScreen
      />
    </div>
  );
}
