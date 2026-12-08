import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { PageHeader, EmptyState } from "@/components/ui";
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

const STATUS: Record<string, { label: string; className: string }> = {
  draft: { label: "Taslak", className: "text-muted" },
  review: { label: "İnceleme", className: "text-warning" },
  approved: { label: "Onaylı", className: "text-success" },
  rejected: { label: "Reddedildi", className: "text-danger" },
};

const FILTERS = ["", "draft", "review", "approved", "rejected"];

function DesignCard({ design }: { design: Design }) {
  const size = design.format?.width ? `${design.format.width}×${design.format.height}` : "";
  const status = STATUS[design.status] ?? { label: design.status, className: "text-muted" };
  return (
    <div className="overflow-hidden rounded-xl border border-border bg-surface transition-colors hover:border-accent/60">
      <Link href={`/designs/${design.id}`} className="relative block">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={mediaContentUrl(design.media_file_id)}
          alt="Tasarım"
          className="aspect-[4/5] w-full object-cover"
        />
        <span
          className={`absolute right-2 top-2 rounded-full bg-background/80 px-2 py-0.5 text-[11px] ${status.className}`}
        >
          {status.label}
        </span>
      </Link>
      <div className="flex items-center justify-between p-3 text-xs text-muted">
        <span>{design.kind}</span>
        <span>{size}</span>
      </div>
    </div>
  );
}

async function DesignGrid({ status }: { status: string }) {
  await connection();
  const query = new URLSearchParams({ limit: "100" });
  if (status) query.set("status", status);

  let designs: Design[] = [];
  try {
    designs = await serverGet<Design[]>(`/api/v1/designs?${query.toString()}`);
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Tasarımlar yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  if (designs.length === 0) {
    return (
      <EmptyState title="Bu filtrede tasarım yok — Tasarım Stüdyosundan oluştur." />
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

export default async function DesignsPage(props: PageProps<"/designs">) {
  const searchParams = await props.searchParams;
  const status = typeof searchParams.status === "string" ? searchParams.status : "";

  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/designs" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Tasarımlar"
          subtitle="Şablonlarla üretilmiş tüm postlar. Orijinal ve AI dosyalardan ayrı tutulur."
        />

        <div className="mb-6 flex flex-wrap items-center gap-1 text-xs">
          <span className="mr-1 text-muted">Durum:</span>
          {FILTERS.map((value) => (
            <Link
              key={value || "all"}
              href={value ? `/designs?status=${value}` : "/designs"}
              className={`rounded-full border px-3 py-1 ${
                status === value
                  ? "border-accent text-accent"
                  : "border-border text-muted hover:text-foreground"
              }`}
            >
              {value ? (STATUS[value]?.label ?? value) : "tümü"}
            </Link>
          ))}
        </div>

        <Suspense
          fallback={
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="aspect-[4/5] animate-pulse rounded-xl bg-surface" />
              ))}
            </div>
          }
        >
          <DesignGrid status={status} />
        </Suspense>
      </main>
    </div>
  );
}
