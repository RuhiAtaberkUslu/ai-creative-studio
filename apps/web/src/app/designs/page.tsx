import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { StudioSidebar } from "@/components/studio-sidebar";
import { mediaContentUrl, serverGet } from "@/lib/api";

type Design = {
  id: string;
  project_id: string;
  template_id: string | null;
  media_file_id: string;
  kind: string;
  format: { width?: number; height?: number };
  status: string;
  created_at: string;
};

function DesignCard({ design }: { design: Design }) {
  const size = design.format?.width ? `${design.format.width}×${design.format.height}` : "";
  return (
    <div className="overflow-hidden rounded-xl border border-border bg-surface transition-colors hover:border-accent/60">
      <Link href={`/designs/${design.id}`}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={mediaContentUrl(design.media_file_id)}
          alt="Tasarım"
          className="aspect-[4/5] w-full object-cover"
        />
      </Link>
      <div className="flex items-center justify-between p-3 text-xs text-muted">
        <span>{design.kind}</span>
        <span>{size}</span>
      </div>
    </div>
  );
}

async function DesignGrid() {
  await connection();
  let designs: Design[] = [];
  try {
    designs = await serverGet<Design[]>("/api/v1/designs?limit=100");
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Tasarımlar yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  if (designs.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
        Henüz tasarım yok. <Link href="/studio" className="text-accent hover:underline">
          Tasarım Stüdyosu
        </Link>
        &apos;ndan oluştur.
      </p>
    );
  }

  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
      {designs.map((design) => (
        <DesignCard key={design.id} design={design} />
      ))}
    </div>
  );
}

export default function DesignsPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/designs" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Tasarımlar</h1>
          <p className="mt-1 text-sm text-muted">
            Şablonlarla üretilmiş tüm postlar. Orijinal ve AI dosyalardan ayrı tutulur.
          </p>
        </header>
        <Suspense
          fallback={
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="aspect-[4/5] animate-pulse rounded-xl bg-surface" />
              ))}
            </div>
          }
        >
          <DesignGrid />
        </Suspense>
      </main>
    </div>
  );
}
