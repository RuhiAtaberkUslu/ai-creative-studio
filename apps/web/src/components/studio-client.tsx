"use client";

import { useEffect, useState } from "react";
import { getPublicApiBaseUrl, mediaContentUrl } from "@/lib/api";
import { api } from "@/lib/client-api";

type Template = {
  id: string;
  name: string;
  palette: { primary?: string; primary_dark?: string };
};

type Project = { id: string; name: string };

type Tour = {
  id: string;
  name: string;
  destination: string | null;
  duration_days: number | null;
  price: string | null;
};

export function StudioClient({ templates }: { templates: Template[] }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [tours, setTours] = useState<Tour[]>([]);
  const [projectId, setProjectId] = useState("");
  const [tourId, setTourId] = useState("");
  const [templateId, setTemplateId] = useState(templates[0]?.id ?? "");
  const [overrides, setOverrides] = useState({
    title: "",
    subtitle: "",
    emphasis: "",
    price_label: "",
  });
  const [resultMediaId, setResultMediaId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<Project[]>("/api/v1/projects")
      .then(setProjects)
      .catch(() => setProjects([]));
  }, []);

  useEffect(() => {
    if (!projectId) return;
    let active = true;
    api
      .get<Tour[]>(`/api/v1/projects/${projectId}/tours`)
      .then((data) => {
        if (!active) return;
        setTours(data);
        setTourId(data[0]?.id ?? "");
      })
      .catch(() => {
        if (active) setTours([]);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  async function generate() {
    if (!projectId || !templateId) return;
    setBusy(true);
    setError(null);
    try {
      const cleanOverrides = Object.fromEntries(
        Object.entries(overrides).filter(([, value]) => value.trim() !== ""),
      );
      const body: Record<string, unknown> = {
        template_id: templateId,
        tour_id: tourId || null,
      };
      if (Object.keys(cleanOverrides).length > 0) body.overrides = cleanOverrides;
      const design = await api.post<{ media_file_id: string }>(
        `/api/v1/projects/${projectId}/designs/render`,
        body,
      );
      setResultMediaId(design.media_file_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tasarım oluşturulamadı");
    } finally {
      setBusy(false);
    }
  }

  const input =
    "rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm outline-none focus:border-accent";
  const base = getPublicApiBaseUrl();

  return (
    <div className="space-y-8">
      {/* Tema galerisi */}
      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted">
          Tema Seç
        </h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-6">
          {templates.map((template) => {
            const active = template.id === templateId;
            return (
              <button
                key={template.id}
                type="button"
                onClick={() => setTemplateId(template.id)}
                className={`overflow-hidden rounded-xl border text-left transition-all ${
                  active
                    ? "border-accent ring-2 ring-accent/40"
                    : "border-border hover:border-accent/60"
                }`}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={`${base}/api/v1/templates/${template.id}/preview.png`}
                  alt={template.name}
                  className="aspect-[4/5] w-full object-cover"
                />
                <div className="flex items-center gap-2 p-2">
                  <span
                    className="h-3 w-3 rounded-full"
                    style={{ background: template.palette.primary }}
                  />
                  <span className="truncate text-xs">{template.name}</span>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_360px]">
        {/* Form */}
        <section className="rounded-xl border border-border bg-surface p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
            İçerik
          </h2>
          <div className="grid gap-3 md:grid-cols-2">
            <label className="text-sm md:col-span-2">
              <span className="mb-1 block text-muted">Proje</span>
              <select
                value={projectId}
                onChange={(e) => {
                  setProjectId(e.target.value);
                  setTours([]);
                  setTourId("");
                }}
                className={`${input} w-full`}
              >
                <option value="">Proje seç…</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="text-sm md:col-span-2">
              <span className="mb-1 block text-muted">Tur (gerçek bilgiler otomatik dolar)</span>
              <select
                value={tourId}
                onChange={(e) => setTourId(e.target.value)}
                className={`${input} w-full`}
                disabled={tours.length === 0}
              >
                <option value="">Tur seç (opsiyonel)…</option>
                {tours.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="text-sm">
              <span className="mb-1 block text-muted">Üst başlık (script)</span>
              <input
                value={overrides.title}
                onChange={(e) => setOverrides({ ...overrides, title: e.target.value })}
                placeholder="Örn. Kış Masalı Gibi"
                className={`${input} w-full`}
              />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-muted">Ana başlık</span>
              <input
                value={overrides.subtitle}
                onChange={(e) => setOverrides({ ...overrides, subtitle: e.target.value })}
                placeholder="Boş bırakılırsa tur adı"
                className={`${input} w-full`}
              />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-muted">Vurgu bandı</span>
              <input
                value={overrides.emphasis}
                onChange={(e) => setOverrides({ ...overrides, emphasis: e.target.value })}
                placeholder="Örn. bu sezon yalnızca 3 tarihte!"
                className={`${input} w-full`}
              />
            </label>
            <label className="text-sm">
              <span className="mb-1 block text-muted">Fiyat (opsiyonel override)</span>
              <input
                value={overrides.price_label}
                onChange={(e) => setOverrides({ ...overrides, price_label: e.target.value })}
                placeholder="Örn. 7.750₺"
                className={`${input} w-full`}
              />
            </label>
          </div>

          <div className="mt-4 flex items-center gap-3">
            <button
              type="button"
              onClick={generate}
              disabled={busy || !projectId || !templateId}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
            >
              {busy ? "Oluşturuluyor…" : "Tasarımı Oluştur"}
            </button>
            {error ? <span className="text-sm text-danger">{error}</span> : null}
          </div>
          <p className="mt-3 text-xs text-muted">
            Not: Şu an hero fotoğraf yerine geçici bir gradyan kullanılıyor. AI hero
            (ComfyUI) hazır olduğunda gerçek fotoğrafla üretilecek.
          </p>
        </section>

        {/* Önizleme */}
        <section className="rounded-xl border border-border bg-surface p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
            Sonuç
          </h2>
          {resultMediaId ? (
            <div className="space-y-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={mediaContentUrl(resultMediaId)}
                alt="Üretilen tasarım"
                className="w-full rounded-lg border border-border"
              />
              <a
                href={mediaContentUrl(resultMediaId)}
                target="_blank"
                rel="noreferrer"
                className="inline-block text-xs text-accent hover:underline"
              >
                Tam boyut aç ↗
              </a>
            </div>
          ) : (
            <div className="flex aspect-[4/5] items-center justify-center rounded-lg border border-dashed border-border text-center text-sm text-muted">
              Tema ve tur seçip &quot;Tasarımı Oluştur&quot; butonuna bas.
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
