"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

export function DesignRegenerateButton({ designId }: { designId: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const design = await api.post<{ id: string }>(`/api/v1/designs/${designId}/regenerate`);
      router.push(`/designs/${design.id}`);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Üretilemedi");
    } finally {
      setBusy(false);
    }
  }

  return (
    <span className="inline-flex items-center gap-2">
      <button
        type="button"
        onClick={run}
        disabled={busy}
        className="rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2 disabled:opacity-50"
      >
        {busy ? "Üretiliyor…" : "Yeniden üret"}
      </button>
      {error ? <span className="text-xs text-danger">{error}</span> : null}
    </span>
  );
}
