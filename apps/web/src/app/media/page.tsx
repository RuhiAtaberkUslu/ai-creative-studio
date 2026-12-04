import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { StudioSidebar } from "@/components/studio-sidebar";
import { mediaContentUrl, serverGet } from "@/lib/api";

type MediaItem = {
  id: string;
  category: string;
  origin: string;
  mime_type: string | null;
  source_provider: string | null;
};

const ORIGIN_LABEL: Record<string, string> = {
  original: "orijinal",
  uploaded: "yüklenen",
  ai_generated: "AI",
  composed: "tasarım",
  export: "export",
};

function workspaceHref(app: string, item: MediaItem) {
  const params = new URLSearchParams({
    asset: item.id,
    name: `${ORIGIN_LABEL[item.origin] ?? item.origin} ${item.id.slice(0, 6)}`,
    from: "/media",
    fromLabel: "Medya",
  });
  return `/workspace/${app}?${params.toString()}`;
}

function MediaCard({ item }: { item: MediaItem }) {
  const label = ORIGIN_LABEL[item.origin] ?? item.origin;
  return (
    <div className="overflow-hidden rounded-xl border border-border bg-surface">
      <div className="flex h-40 items-center justify-center bg-background">
        {item.mime_type?.startsWith("image/") ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={mediaContentUrl(item.id)}
            alt={label}
            className="h-full w-full object-cover"
          />
        ) : (
          <span className="text-xs text-muted">{item.mime_type}</span>
        )}
      </div>
      <div className="space-y-2 p-3">
        <div className="flex items-center justify-between text-xs text-muted">
          <span className="rounded-full border border-border px-2 py-0.5">{label}</span>
          {item.source_provider ? <span>{item.source_provider}</span> : null}
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <Link
            href={workspaceHref("photocraft", item)}
            className="rounded-md bg-surface-2 px-2 py-1 hover:bg-surface"
          >
            Studio Photo&apos;da düzenle
          </Link>
          <Link
            href={workspaceHref("vectorcraft", item)}
            className="rounded-md bg-surface-2 px-2 py-1 hover:bg-surface"
          >
            Vektör
          </Link>
        </div>
      </div>
    </div>
  );
}

async function MediaGrid() {
  await connection();
  let items: MediaItem[] = [];
  try {
    const res = await serverGet<{ items: MediaItem[] }>(
      "/api/v1/media?category=image&limit=100",
    );
    items = res.items;
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Medya yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  if (items.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
        Henüz görsel yok. Proje detayından AI görseli üret ya da marka varlığı yükle.
      </p>
    );
  }

  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
      {items.map((item) => (
        <MediaCard key={item.id} item={item} />
      ))}
    </div>
  );
}

export default function MediaPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/media" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Medya</h1>
          <p className="mt-1 text-sm text-muted">
            Tüm görseller tek yerde. Her varlığı doğrudan editörde düzenleyebilirsin —
            sonuç yeni sürüm olarak buraya döner.
          </p>
        </header>
        <Suspense
          fallback={
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="h-56 animate-pulse rounded-xl bg-surface" />
              ))}
            </div>
          }
        >
          <MediaGrid />
        </Suspense>
      </main>
    </div>
  );
}
