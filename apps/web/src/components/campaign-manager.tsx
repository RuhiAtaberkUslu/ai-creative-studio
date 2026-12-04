"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

export type Campaign = {
  id: string;
  name: string;
  status: string;
  objective: string | null;
  tour_id: string | null;
};

export type TourOption = { id: string; name: string };

const STATUS_LABEL: Record<string, string> = {
  draft: "Taslak",
  generating: "Üretiliyor",
  review: "İnceleme",
  approved: "Onaylı",
};

export function CampaignManager({
  projectId,
  campaigns,
  tours,
}: {
  projectId: string;
  campaigns: Campaign[];
  tours: TourOption[];
}) {
  const router = useRouter();
  const [name, setName] = useState("");
  const [objective, setObjective] = useState("");
  const [tourId, setTourId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/v1/projects/${projectId}/campaigns`, {
        name: name.trim(),
        objective: objective || null,
        tour_id: tourId || null,
      });
      setName("");
      setObjective("");
      setTourId("");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kampanya eklenemedi");
    } finally {
      setBusy(false);
    }
  }

  const input =
    "rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm outline-none focus:border-accent";

  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
        Kampanyalar
      </h2>

      <form onSubmit={onSubmit} className="mb-6 flex flex-wrap gap-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Kampanya adı *"
          className={`${input} min-w-56 flex-1`}
        />
        <input
          value={objective}
          onChange={(e) => setObjective(e.target.value)}
          placeholder="Amaç"
          className={`${input} min-w-40 flex-1`}
        />
        <select value={tourId} onChange={(e) => setTourId(e.target.value)} className={input}>
          <option value="">Tur seç (opsiyonel)</option>
          {tours.map((tour) => (
            <option key={tour.id} value={tour.id}>
              {tour.name}
            </option>
          ))}
        </select>
        <button
          type="submit"
          disabled={busy || !name.trim()}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
        >
          {busy ? "Ekleniyor…" : "Ekle"}
        </button>
      </form>
      {error ? <p className="mb-4 text-sm text-danger">{error}</p> : null}

      {campaigns.length === 0 ? (
        <p className="text-sm text-muted">Henüz kampanya yok.</p>
      ) : (
        <ul className="space-y-2">
          {campaigns.map((campaign) => (
            <li
              key={campaign.id}
              className="flex items-center justify-between rounded-lg border border-border bg-surface-2 p-3"
            >
              <div>
                <p className="font-medium">{campaign.name}</p>
                <p className="text-xs text-muted">
                  {STATUS_LABEL[campaign.status] ?? campaign.status}
                  {campaign.objective ? ` · ${campaign.objective}` : ""}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
