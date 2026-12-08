"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

/** Yayınlanmış içeriklerin metriklerini gerçek kaynaktan çeker (salt-okuma). */
export function AnalyticsRefresh() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.post<{ collected: number }>(
        "/api/v1/analytics/collect-due",
      );
      setMessage(
        res.collected > 0
          ? `${res.collected} içerik için metrik güncellendi.`
          : "Güncellenecek yeni metrik yok.",
      );
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "İşlem başarısız");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <button
        type="button"
        onClick={run}
        disabled={busy}
        className="rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-accent-fg disabled:opacity-50"
      >
        {busy ? "Çekiliyor…" : "Metrikleri yenile"}
      </button>
      {message ? <span className="text-xs text-success">{message}</span> : null}
      {error ? <span className="text-xs text-danger">{error}</span> : null}
    </div>
  );
}
