import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { connection } from "next/server";
import { ApprovalSubmitButton } from "@/components/approval-submit-button";
import { DesignDeleteButton } from "@/components/design-delete-button";
import { DesignRegenerateButton } from "@/components/design-regenerate-button";
import { StudioSidebar } from "@/components/studio-sidebar";
import { ApiError, mediaContentUrl, serverGet } from "@/lib/api";

type Design = {
  id: string;
  project_id: string;
  template_id: string | null;
  media_file_id: string;
  kind: string;
  format: { width?: number; height?: number };
  layers: {
    data?: Record<string, unknown>;
    template?: string;
    svg_media_id?: string;
    ora_media_id?: string;
  };
  status: string;
  created_at: string;
};

type QcCheck = {
  id: string;
  label: string;
  status: string;
  detail: string;
  suggestion: string | null;
};

type QcReport = {
  status: string;
  passed: number;
  warned: number;
  failed: number;
  checks: QcCheck[];
};

const STATUS_LABEL: Record<string, string> = {
  draft: "Taslak",
  review: "İnceleme",
  approved: "Onaylı",
  rejected: "Reddedildi",
};
const KIND_LABEL: Record<string, string> = {
  post: "Gönderi",
  story: "Story",
  reel: "Reels",
  ad: "Reklam",
};

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-border py-2 text-sm last:border-0">
      <span className="text-muted">{label}</span>
      <span className="text-right">{value}</span>
    </div>
  );
}

async function DesignDetail({ id }: { id: string }) {
  await connection();

  let design: Design;
  try {
    design = await serverGet<Design>(`/api/v1/designs/${id}`);
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) notFound();
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Tasarım yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  let qc: QcReport | null = null;
  try {
    qc = await serverGet<QcReport>(`/api/v1/designs/${id}/qc`);
  } catch {
    qc = null;
  }

  const data = (design.layers?.data ?? {}) as Record<string, unknown>;
  const svgId = design.layers?.svg_media_id;
  const oraId = design.layers?.ora_media_id;
  const size = design.format?.width
    ? `${design.format.width}×${design.format.height}`
    : "—";

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
      <div className="overflow-hidden rounded-xl border border-border bg-surface">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={mediaContentUrl(design.media_file_id)}
          alt="Tasarım"
          className="w-full"
        />
      </div>

      <aside className="space-y-4">
        <div className="rounded-xl border border-border bg-surface p-4">
          <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">
            Bilgiler
          </h2>
          <Row label="Durum" value={STATUS_LABEL[design.status] ?? design.status} />
          <Row label="Boyut" value={size} />
          <Row label="Şablon" value={design.layers?.template ?? "—"} />
          <Row label="Tip" value={KIND_LABEL[design.kind] ?? design.kind} />
          <Row
            label="Tarih"
            value={new Date(design.created_at).toLocaleString("tr-TR")}
          />
        </div>

        <div className="rounded-xl border border-border bg-surface p-4">
          <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">
            Kullanılan içerik
          </h2>
          <div className="space-y-2 text-sm">
            {Object.entries(data)
              .filter(([, value]) => value && String(value).trim() !== "")
              .map(([key, value]) => (
                <div key={key}>
                  <p className="text-xs text-muted">{key}</p>
                  <p>{Array.isArray(value) ? value.join(", ") : String(value)}</p>
                </div>
              ))}
          </div>
        </div>

        {qc ? (
          <div className="rounded-xl border border-border bg-surface p-4">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
                Kalite Kontrol
              </h2>
              <span
                className={
                  qc.status === "ok"
                    ? "text-xs text-success"
                    : qc.status === "review"
                      ? "text-xs text-warning"
                      : "text-xs text-danger"
                }
              >
                {qc.status === "ok"
                  ? "Sorunsuz"
                  : qc.status === "review"
                    ? `${qc.warned} uyarı`
                    : `${qc.failed} hata`}
              </span>
            </div>
            <ul className="space-y-1.5 text-sm">
              {qc.checks.map((check) => (
                <li key={check.id} className="flex gap-2">
                  <span
                    className={
                      check.status === "pass"
                        ? "text-success"
                        : check.status === "warn"
                          ? "text-warning"
                          : "text-danger"
                    }
                  >
                    {check.status === "pass" ? "✓" : check.status === "warn" ? "!" : "✕"}
                  </span>
                  <div>
                    <span>{check.label}</span>
                    <span className="ml-1 text-xs text-muted">{check.detail}</span>
                    {check.suggestion && check.status !== "pass" ? (
                      <p className="text-xs text-muted">↳ {check.suggestion}</p>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center gap-3">
          <a
            href={mediaContentUrl(design.media_file_id)}
            target="_blank"
            rel="noreferrer"
            className="rounded-lg bg-accent px-3 py-2 text-sm font-medium text-accent-fg"
          >
            Tam boyut aç ↗
          </a>
          <Link
            href={`/workspace/vectorcraft?asset=${svgId ?? design.media_file_id}&name=${encodeURIComponent(
              design.layers?.template ?? "tasarim",
            )}&from=/designs/${design.id}&fromLabel=Tasarım`}
            className="rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2"
          >
            Vektörde düzenle
          </Link>
          {svgId ? (
            <a
              href={mediaContentUrl(svgId)}
              download
              className="rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2"
            >
              Katmanlı SVG indir
            </a>
          ) : null}
          {oraId ? (
            <a
              href={mediaContentUrl(oraId)}
              download
              className="rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2"
            >
              Katmanlı ORA indir (PhotoCraft)
            </a>
          ) : null}
          <Link
            href={`/projects/${design.project_id}`}
            className="rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2"
          >
            Projeye git
          </Link>
          {design.status === "draft" || design.status === "rejected" ? (
            <ApprovalSubmitButton designId={design.id} />
          ) : design.status === "review" ? (
            <span className="rounded-lg border border-warning/50 px-3 py-2 text-sm text-warning">
              Onay bekliyor
            </span>
          ) : design.status === "approved" ? (
            <span className="rounded-lg border border-success/50 px-3 py-2 text-sm text-success">
              Onaylandı ✓
            </span>
          ) : null}
          <DesignRegenerateButton designId={design.id} />
          <DesignDeleteButton designId={design.id} />
        </div>
      </aside>
    </div>
  );
}

export default async function DesignPage(props: PageProps<"/designs/[id]">) {
  const { id } = await props.params;
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/designs" />
      <main className="flex-1 p-8">
        <Link href="/designs" className="text-sm text-muted hover:underline">
          ← Tasarımlar
        </Link>
        <div className="mt-2">
        <Suspense
          fallback={<div className="h-96 animate-pulse rounded-xl bg-surface" />}
        >
          <DesignDetail id={id} />
        </Suspense>
        </div>
      </main>
    </div>
  );
}
