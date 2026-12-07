import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { MediaDeleteButton } from "@/components/media-delete-button";
import { StudioSidebar } from "@/components/studio-sidebar";
import { mediaContentUrl, serverGet } from "@/lib/api";

type MediaItem = {
  id: string;
  category: string;
  origin: string;
  mime_type: string | null;
  source_provider: string | null;
  width: number | null;
  height: number | null;
  size_bytes: number | null;
};

const ORIGIN_LABEL: Record<string, string> = {
  original: "orijinal",
  uploaded: "yüklenen",
  ai_generated: "AI",
  composed: "tasarım",
  export: "export",
};

const ORIGINS = ["", "ai_generated", "uploaded", "composed", "original"];
const CATEGORIES = ["image", "video", "audio", "document"];

function formatBytes(bytes: number | null): string {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function workspaceHref(app: string, item: MediaItem) {
  const params = new URLSearchParams({
    asset: item.id,
    name: `${ORIGIN_LABEL[item.origin] ?? item.origin} ${item.id.slice(0, 6)}`,
    from: "/media",
    fromLabel: "Medya",
  });
  return `/workspace/${app}?${params.toString()}`;
}

function FilterChips({ origin, category }: { origin: string; category: string }) {
  return (
    <div className="mb-6 flex flex-wrap items-center gap-3 text-sm">
      <div className="flex flex-wrap items-center gap-1">
        <span className="mr-1 text-xs text-muted">Kaynak:</span>
        {ORIGINS.map((value) => (
          <Link
            key={value || "all"}
            href={value ? `/media?origin=${value}` : "/media"}
            className={`rounded-full border px-3 py-1 text-xs ${
              origin === value
                ? "border-accent text-accent"
                : "border-border text-muted hover:text-foreground"
            }`}
          >
            {value ? ORIGIN_LABEL[value] : "tümü"}
          </Link>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-1">
        <span className="mr-1 text-xs text-muted">Tür:</span>
        {CATEGORIES.map((value) => (
          <Link
            key={value}
            href={`/media?category=${value}${origin ? `&origin=${origin}` : ""}`}
            className={`rounded-full border px-3 py-1 text-xs ${
              category === value
                ? "border-accent text-accent"
                : "border-border text-muted hover:text-foreground"
            }`}
          >
            {value}
          </Link>
        ))}
      </div>
    </div>
  );
}

const RENDERABLE_IMAGE = new Set([
  "image/png",
  "image/jpeg",
  "image/jpg",
  "image/webp",
  "image/gif",
  "image/svg+xml",
  "image/avif",
]);

function MediaPreview({ item }: { item: MediaItem }) {
  if (item.category === "video") {
    return (
      <div className="relative h-full w-full">
        <video
          src={`${mediaContentUrl(item.id)}#t=0.2`}
          muted
          playsInline
          preload="metadata"
          className="h-full w-full object-cover"
        />
        <span className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <span className="rounded-full bg-black/50 px-2 py-1 text-xs text-white">▶</span>
        </span>
      </div>
    );
  }
  if (item.category === "image" && item.mime_type && RENDERABLE_IMAGE.has(item.mime_type)) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={mediaContentUrl(item.id)} alt={item.origin} className="h-full w-full object-cover" />;
  }
  const ext = (item.mime_type ?? "dosya").split("/").pop() ?? "dosya";
  return <span className="text-xs uppercase text-muted">{item.category} · {ext}</span>;
}

function MediaCard({ item }: { item: MediaItem }) {
  const label = ORIGIN_LABEL[item.origin] ?? item.origin;
  const dims = item.width && item.height ? `${item.width}×${item.height}` : "";
  return (
    <div className="overflow-hidden rounded-xl border border-border bg-surface">
      <div className="flex h-40 items-center justify-center bg-background">
        <MediaPreview item={item} />
      </div>
      <div className="space-y-2 p-3">
        <div className="flex items-center justify-between text-xs text-muted">
          <span className="rounded-full border border-border px-2 py-0.5">{label}</span>
          <span>
            {dims}
            {dims && item.size_bytes ? " · " : ""}
            {formatBytes(item.size_bytes)}
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Link
            href={workspaceHref("photocraft", item)}
            className="rounded-md bg-surface-2 px-2 py-1 hover:bg-surface"
          >
            Düzenle
          </Link>
          <a
            href={mediaContentUrl(item.id)}
            target="_blank"
            rel="noreferrer"
            className="rounded-md bg-surface-2 px-2 py-1 hover:bg-surface"
          >
            Aç ↗
          </a>
          <span className="ml-auto">
            <MediaDeleteButton mediaId={item.id} />
          </span>
        </div>
      </div>
    </div>
  );
}

async function MediaGrid({ origin, category }: { origin: string; category: string }) {
  await connection();
  const query = new URLSearchParams({ limit: "100" });
  if (origin) query.set("origin", origin);
  if (category) query.set("category", category);

  let items: MediaItem[] = [];
  try {
    const res = await serverGet<{ items: MediaItem[] }>(`/api/v1/media?${query.toString()}`);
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
        Bu filtrede sonuç yok.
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

export default async function MediaPage(props: PageProps<"/media">) {
  const searchParams = await props.searchParams;
  const origin = typeof searchParams.origin === "string" ? searchParams.origin : "";
  const category = typeof searchParams.category === "string" ? searchParams.category : "";

  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/media" />
      <main className="flex-1 p-8">
        <header className="mb-4">
          <h1 className="text-2xl font-semibold">Medya</h1>
          <p className="mt-1 text-sm text-muted">
            Tüm görseller tek yerde. Doğrudan editörde düzenleyebilir ya da silebilirsin.
          </p>
        </header>

        <FilterChips origin={origin} category={category} />

        <Suspense
          fallback={
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="h-56 animate-pulse rounded-xl bg-surface" />
              ))}
            </div>
          }
        >
          <MediaGrid origin={origin} category={category} />
        </Suspense>
      </main>
    </div>
  );
}
