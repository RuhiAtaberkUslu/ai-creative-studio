"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";

export type Tour = {
  id: string;
  name: string;
  destination: string | null;
  start_date: string | null;
  end_date: string | null;
  duration_days: number | null;
  price: string | null;
  currency: string | null;
  inclusions: string[];
};

export function TourManager({
  projectId,
  tours,
}: {
  projectId: string;
  tours: Tour[];
}) {
  const router = useRouter();
  const [form, setForm] = useState({
    name: "",
    destination: "",
    start_date: "",
    end_date: "",
    duration_days: "",
    price: "",
    currency: "TRY",
    inclusions: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function set<K extends keyof typeof form>(key: K, value: string) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!form.name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const payload: Record<string, unknown> = {
        name: form.name.trim(),
        destination: form.destination || null,
        start_date: form.start_date || null,
        end_date: form.end_date || null,
        duration_days: form.duration_days ? Number(form.duration_days) : null,
        price: form.price ? form.price : null,
        currency: form.currency || null,
        inclusions: form.inclusions
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      };
      await api.post(`/api/v1/projects/${projectId}/tours`, payload);
      setForm({
        name: "",
        destination: "",
        start_date: "",
        end_date: "",
        duration_days: "",
        price: "",
        currency: "TRY",
        inclusions: "",
      });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tur eklenemedi");
    } finally {
      setBusy(false);
    }
  }

  async function remove(tourId: string) {
    await api.del(`/api/v1/projects/${projectId}/tours/${tourId}`);
    router.refresh();
  }

  const input =
    "rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm outline-none focus:border-accent";

  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
        Turlar
      </h2>

      <form onSubmit={onSubmit} className="mb-6 grid gap-2 md:grid-cols-2">
        <input
          value={form.name}
          onChange={(e) => set("name", e.target.value)}
          placeholder="Tur adı *"
          className={`${input} md:col-span-2`}
        />
        <input
          value={form.destination}
          onChange={(e) => set("destination", e.target.value)}
          placeholder="Destinasyon"
          className={input}
        />
        <input
          value={form.duration_days}
          onChange={(e) => set("duration_days", e.target.value)}
          placeholder="Süre (gün)"
          type="number"
          className={input}
        />
        <input
          value={form.start_date}
          onChange={(e) => set("start_date", e.target.value)}
          type="date"
          className={input}
        />
        <input
          value={form.end_date}
          onChange={(e) => set("end_date", e.target.value)}
          type="date"
          className={input}
        />
        <input
          value={form.price}
          onChange={(e) => set("price", e.target.value)}
          placeholder="Fiyat (örn. 14999.00)"
          className={input}
        />
        <input
          value={form.currency}
          onChange={(e) => set("currency", e.target.value)}
          placeholder="Para birimi"
          className={input}
        />
        <input
          value={form.inclusions}
          onChange={(e) => set("inclusions", e.target.value)}
          placeholder="Dahil olanlar (virgülle)"
          className={`${input} md:col-span-2`}
        />
        <div className="md:col-span-2">
          <button
            type="submit"
            disabled={busy || !form.name.trim()}
            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
          >
            {busy ? "Ekleniyor…" : "Tur Ekle"}
          </button>
        </div>
      </form>
      {error ? <p className="mb-4 text-sm text-danger">{error}</p> : null}

      {tours.length === 0 ? (
        <p className="text-sm text-muted">Henüz tur yok.</p>
      ) : (
        <ul className="space-y-2">
          {tours.map((tour) => (
            <li
              key={tour.id}
              className="flex items-start justify-between rounded-lg border border-border bg-surface-2 p-3"
            >
              <div>
                <p className="font-medium">{tour.name}</p>
                <p className="text-xs text-muted">
                  {tour.destination ?? "—"}
                  {tour.duration_days ? ` · ${tour.duration_days} gün` : ""}
                  {tour.price ? ` · ${tour.price} ${tour.currency ?? ""}` : ""}
                </p>
                {tour.inclusions.length > 0 ? (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {tour.inclusions.map((item) => (
                      <span
                        key={item}
                        className="rounded-full border border-border px-2 py-0.5 text-[11px] text-muted"
                      >
                        {item}
                      </span>
                    ))}
                  </div>
                ) : null}
              </div>
              <button
                type="button"
                onClick={() => remove(tour.id)}
                className="text-xs text-danger hover:underline"
              >
                sil
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
