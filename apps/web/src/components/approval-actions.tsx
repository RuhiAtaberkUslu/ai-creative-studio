"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

export function ApprovalActions({ approvalId }: { approvalId: string }) {
  const router = useRouter();
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function decide(kind: "approve" | "reject") {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/v1/approvals/${approvalId}/${kind}`, {
        comment: comment || null,
      });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "İşlem başarısız");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-2">
      <input
        value={comment}
        onChange={(e) => setComment(e.target.value)}
        placeholder="Not (opsiyonel)"
        className="w-full rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm"
      />
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => decide("approve")}
          disabled={busy}
          className="rounded-md bg-success px-3 py-1.5 text-xs font-medium text-black disabled:opacity-50"
        >
          Onayla
        </button>
        <button
          type="button"
          onClick={() => decide("reject")}
          disabled={busy}
          className="rounded-md border border-danger/50 px-3 py-1.5 text-xs text-danger disabled:opacity-50"
        >
          Reddet
        </button>
        {error ? <span className="text-xs text-danger">{error}</span> : null}
      </div>
    </div>
  );
}
