"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

export function ApprovalActions({
  approvalId,
  state,
}: {
  approvalId: string;
  state: string;
}) {
  const router = useRouter();
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function call(path: string, body?: unknown) {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/v1/approvals/${approvalId}/${path}`, body);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "İşlem başarısız");
    } finally {
      setBusy(false);
    }
  }

  const isRevision = state === "changes_requested";
  const isApproved = state === "approved";
  const isScheduled = state === "scheduled";
  const isDecision = state === "in_review" || isRevision;

  const input =
    "w-full rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm outline-none focus:border-accent";

  return (
    <div className="space-y-2">
      {isDecision ? (
        <input
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder={isRevision ? "Değişiklik notu (gerekli)" : "Not (opsiyonel)"}
          className={input}
        />
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        {state === "in_review" ? (
          <button
            type="button"
            onClick={() => call("approve", { comment: comment || null })}
            disabled={busy}
            className="rounded-md bg-success px-3 py-1.5 text-xs font-medium text-black disabled:opacity-50"
          >
            Onayla
          </button>
        ) : null}

        {isDecision ? (
          <button
            type="button"
            onClick={() => call("request-changes", { note: comment })}
            disabled={busy || comment.trim().length === 0}
            className="rounded-md border border-danger/50 px-3 py-1.5 text-xs text-danger disabled:opacity-50"
          >
            Değişiklik iste
          </button>
        ) : null}

        {isRevision ? (
          <button
            type="button"
            onClick={() => call("resubmit")}
            disabled={busy}
            className="rounded-md border border-border px-3 py-1.5 text-xs disabled:opacity-50"
          >
            Yeniden gönder
          </button>
        ) : null}

        {isApproved ? (
          <button
            type="button"
            onClick={() => call("schedule", {})}
            disabled={busy}
            className="rounded-md border border-border px-3 py-1.5 text-xs disabled:opacity-50"
          >
            Zamanla
          </button>
        ) : null}

        {isApproved || isScheduled ? (
          <button
            type="button"
            onClick={() => call("publish-meta")}
            disabled={busy}
            className="rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-accent-fg disabled:opacity-50"
          >
            {busy ? "Yayınlanıyor…" : "Yayınla (Meta)"}
          </button>
        ) : null}

        {error ? <span className="text-xs text-danger">{error}</span> : null}
      </div>
    </div>
  );
}
