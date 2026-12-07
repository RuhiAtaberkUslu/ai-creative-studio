"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApprovalActions } from "@/components/approval-actions";
import { mediaContentUrl } from "@/lib/api";
import { api } from "@/lib/client-api";

type Design = {
  id: string;
  media_file_id: string;
  kind: string;
  format: { width?: number; height?: number };
  layers?: { template?: string };
  status: string;
};
type Qc = { status: string; warned: number; failed: number };
type Video = { id: string; title: string; output_file_id: string | null; status: string };

export function PreviewDrawer({
  designId,
  videoId,
  approvalId,
  approvalState,
  onClose,
}: {
  designId?: string;
  videoId?: string;
  approvalId?: string;
  approvalState?: string;
  onClose: () => void;
}) {
  const [design, setDesign] = useState<Design | null>(null);
  const [qc, setQc] = useState<Qc | null>(null);
  const [video, setVideo] = useState<Video | null>(null);

  useEffect(() => {
    if (designId) {
      api.get<Design>(`/api/v1/designs/${designId}`).then(setDesign).catch(() => {});
      api.get<Qc>(`/api/v1/designs/${designId}/qc`).then(setQc).catch(() => {});
    } else if (videoId) {
      api.get<Video>(`/api/v1/videos/${videoId}`).then(setVideo).catch(() => {});
    }
  }, [designId, videoId]);

  const fullHref = designId ? `/designs/${designId}` : videoId ? `/videos/${videoId}` : null;

  return (
    <div className="fixed inset-0 z-50 flex">
      <button
        type="button"
        aria-label="Kapat"
        onClick={onClose}
        className="flex-1 cursor-default bg-black/60"
      />
      <aside className="flex w-full max-w-[460px] flex-col overflow-y-auto border-l border-border bg-surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">Önizleme</h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-border px-2 py-1 text-xs hover:bg-surface-2"
          >
            Kapat ✕
          </button>
        </div>

        <div className="overflow-hidden rounded-xl border border-border bg-background">
          {design ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={mediaContentUrl(design.media_file_id)} alt="Tasarım" className="w-full" />
          ) : video?.output_file_id ? (
            <video
              src={mediaContentUrl(video.output_file_id)}
              controls
              className="w-full"
            />
          ) : (
            <div className="flex h-40 items-center justify-center text-sm text-muted">
              Yükleniyor…
            </div>
          )}
        </div>

        {video ? <p className="mt-3 text-sm font-medium">{video.title}</p> : null}

        {design ? (
          <div className="mt-3 space-y-1 text-sm">
            <p>
              <span className="text-muted">Şablon: </span>
              {design.layers?.template ?? "—"}
            </p>
            <p>
              <span className="text-muted">Boyut: </span>
              {design.format?.width}×{design.format?.height}
            </p>
            {qc ? (
              <p>
                <span className="text-muted">Kalite: </span>
                {qc.status === "ok" ? "sorunsuz" : qc.status === "review" ? `${qc.warned} uyarı` : `${qc.failed} hata`}
              </p>
            ) : null}
          </div>
        ) : null}

        {approvalId && approvalState ? (
          <div className="mt-4 border-t border-border pt-4">
            <ApprovalActions approvalId={approvalId} state={approvalState} />
          </div>
        ) : null}

        {fullHref ? (
          <Link
            href={fullHref}
            onClick={onClose}
            className="mt-4 rounded-lg bg-accent px-3 py-2 text-center text-sm font-medium text-accent-fg"
          >
            Tam sayfa aç →
          </Link>
        ) : null}
      </aside>
    </div>
  );
}
