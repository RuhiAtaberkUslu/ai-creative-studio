"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { api } from "@/lib/client-api";
import { mediaContentUrl } from "@/lib/api";

export type BrandAsset = {
  id: string;
  kind: string;
  role: string | null;
  is_primary: boolean;
  media_file: { id: string; mime_type: string | null; width: number | null; height: number | null };
};

const KINDS = [
  { value: "logo", label: "Logo" },
  { value: "alt_logo", label: "Alternatif Logo" },
  { value: "font", label: "Font" },
  { value: "reference", label: "Referans Görsel" },
  { value: "liked", label: "Beğenilen" },
  { value: "rejected", label: "Reddedilen" },
];

export function AssetManager({
  brandId,
  assets,
}: {
  brandId: string;
  assets: BrandAsset[];
}) {
  const router = useRouter();
  const fileRef = useRef<HTMLInputElement>(null);
  const [kind, setKind] = useState("logo");
  const [isPrimary, setIsPrimary] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onUpload(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("kind", kind);
      form.append("is_primary", String(isPrimary));
      await api.postForm(`/api/v1/brands/${brandId}/assets`, form);
      if (fileRef.current) fileRef.current.value = "";
      setIsPrimary(false);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Yüklenemedi");
    } finally {
      setBusy(false);
    }
  }

  async function setPrimary(assetId: string) {
    await api.post(`/api/v1/brands/${brandId}/assets/${assetId}/primary`);
    router.refresh();
  }

  async function remove(assetId: string) {
    await api.del(`/api/v1/brands/${brandId}/assets/${assetId}`);
    router.refresh();
  }

  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
        Marka Varlıkları
      </h2>

      <form onSubmit={onUpload} className="mb-6 flex flex-wrap items-end gap-3">
        <label className="text-sm">
          <span className="mb-1 block text-muted">Dosya</span>
          <input
            ref={fileRef}
            type="file"
            className="block text-sm file:mr-2 file:rounded-md file:border-0 file:bg-surface-2 file:px-3 file:py-1.5 file:text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">Tür</span>
          <select
            value={kind}
            onChange={(e) => setKind(e.target.value)}
            className="rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm"
          >
            {KINDS.map((k) => (
              <option key={k.value} value={k.value}>
                {k.label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={isPrimary}
            onChange={(e) => setIsPrimary(e.target.checked)}
          />
          Birincil
        </label>
        <button
          type="submit"
          disabled={busy}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
        >
          {busy ? "Yükleniyor…" : "Yükle"}
        </button>
      </form>
      {error ? <p className="mb-4 text-sm text-danger">{error}</p> : null}

      {assets.length === 0 ? (
        <p className="text-sm text-muted">Henüz varlık yok.</p>
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {assets.map((asset) => (
            <div
              key={asset.id}
              className="overflow-hidden rounded-lg border border-border bg-surface-2"
            >
              <div className="flex h-28 items-center justify-center bg-background">
                {asset.media_file.mime_type?.startsWith("image/") ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={mediaContentUrl(asset.media_file.id)}
                    alt={asset.kind}
                    className="h-full w-full object-contain"
                  />
                ) : (
                  <span className="text-xs text-muted">{asset.media_file.mime_type}</span>
                )}
              </div>
              <div className="p-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium">{asset.kind}</span>
                  {asset.is_primary ? (
                    <span className="text-[10px] text-success">birincil</span>
                  ) : null}
                </div>
                <div className="mt-2 flex gap-2 text-[11px]">
                  {!asset.is_primary ? (
                    <button
                      type="button"
                      onClick={() => setPrimary(asset.id)}
                      className="text-accent hover:underline"
                    >
                      birincil yap
                    </button>
                  ) : null}
                  <button
                    type="button"
                    onClick={() => remove(asset.id)}
                    className="text-danger hover:underline"
                  >
                    sil
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
