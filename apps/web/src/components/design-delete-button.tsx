"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

export function DesignDeleteButton({ designId }: { designId: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  async function onDelete() {
    if (!window.confirm("Bu tasarım silinsin mi?")) return;
    setBusy(true);
    try {
      await api.del(`/api/v1/designs/${designId}`);
      router.push("/designs");
      router.refresh();
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Silinemedi");
      setBusy(false);
    }
  }

  return (
    <button
      type="button"
      onClick={onDelete}
      disabled={busy}
      className="rounded-lg border border-danger/50 px-3 py-2 text-sm text-danger hover:bg-danger/10 disabled:opacity-50"
    >
      {busy ? "Siliniyor…" : "Tasarımı Sil"}
    </button>
  );
}
