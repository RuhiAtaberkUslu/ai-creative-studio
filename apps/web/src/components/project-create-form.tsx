"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

export function ProjectCreateForm() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [type, setType] = useState("campaign");
  const [status, setStatus] = useState("draft");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await api.post<{ id: string }>("/api/v1/projects", {
        name: name.trim(),
        project_type: type,
        status,
      });
      setName("");
      router.refresh();
      router.push(`/projects/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Oluşturulamadı");
    } finally {
      setBusy(false);
    }
  }

  const selectClass =
    "rounded-lg border border-border bg-surface-2 px-2 py-2 text-sm";

  return (
    <form
      onSubmit={onSubmit}
      className="rounded-xl border border-border bg-surface p-4"
    >
      <label className="mb-2 block text-sm font-medium">Yeni proje</label>
      <div className="flex flex-wrap gap-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Örn. Kapadokya Yaz Kampanyası"
          className="min-w-64 flex-1 rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm outline-none focus:border-accent"
        />
        <select value={type} onChange={(e) => setType(e.target.value)} className={selectClass}>
          <option value="campaign">Kampanya</option>
          <option value="catalog">Katalog</option>
          <option value="video">Video</option>
          <option value="single">Tekil</option>
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} className={selectClass}>
          <option value="draft">Taslak</option>
          <option value="active">Aktif</option>
          <option value="archived">Arşiv</option>
        </select>
        <button
          type="submit"
          disabled={busy || !name.trim()}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
        >
          {busy ? "Oluşturuluyor…" : "Oluştur"}
        </button>
      </div>
      {error ? <p className="mt-2 text-sm text-danger">{error}</p> : null}
    </form>
  );
}
