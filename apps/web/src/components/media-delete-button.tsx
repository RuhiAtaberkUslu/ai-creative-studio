"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

export function MediaDeleteButton({ mediaId }: { mediaId: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  async function onDelete() {
    if (!window.confirm("Bu medya silinsin mi?")) return;
    setBusy(true);
    try {
      await api.del(`/api/v1/media/${mediaId}`);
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
      className="text-danger hover:underline disabled:opacity-50"
    >
      {busy ? "…" : "sil"}
    </button>
  );
}
