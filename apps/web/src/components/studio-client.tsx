"use client";

import { useEffect, useState } from "react";
import { getPublicApiBaseUrl, mediaContentUrl } from "@/lib/api";
import { api, postForObjectUrl } from "@/lib/client-api";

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

type MediaItem = { id: string; origin: string; mime_type: string | null };

type DesignItem = { id: string; media_file_id: string; kind: string };

type Format = { id: string; name: string; width: number; height: number };

const EMPTY_OVERRIDES = { title: "", subtitle: "", emphasis: "", price_label: "" };

export function StudioClient({ templates }: { templates: Template[] }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [tours, setTours] = useState<Tour[]>([]);
  const [heroOptions, setHeroOptions] = useState<MediaItem[]>([]);
  const [projectDesigns, setProjectDesigns] = useState<DesignItem[]>([]);
  const [formats, setFormats] = useState<Format[]>([]);
  const [formatId, setFormatId] = useState("portrait");
  const [projectId, setProjectId] = useState("");
  const [tourId, setTourId] = useState("");
  const [heroMediaId, setHeroMediaId] = useState("");
  const [templateId, setTemplateId] = useState(templates[0]?.id ?? "");
  const [overrides, setOverrides] = useState(EMPTY_OVERRIDES);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [resultMediaId, setResultMediaId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const base = getPublicApiBaseUrl();
  const input =
    "rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm outline-none focus:border-accent";

  useEffect(() => {
    api
      .get<Project[]>("/api/v1/projects")
      .then(setProjects)
      .catch(() => setProjects([]));
  }, []);

  useEffect(() => {
    api
      .get<Format[]>("/api/v1/templates/formats")
      .then(setFormats)
      .catch(() => setFormats([]));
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
    api
      .get<{ items: MediaItem[] }>(
        `/api/v1/media?project_id=${projectId}&category=image&limit=24`,
      )
      .then((res) => {
        if (!active) return;
        setHeroOptions(
          res.items.filter(
            (item) => item.origin === "ai_generated" || item.origin === "uploaded",
          ),
        );
      })
      .catch(() => {
        if (active) setHeroOptions([]);
      });
    api
      .get<DesignItem[]>(`/api/v1/designs?project_id=${projectId}`)
      .then((data) => {
        if (active) setProjectDesigns(data);
      })
      .catch(() => {
        if (active) setProjectDesigns([]);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  // Canlı önizleme (debounce).
  useEffect(() => {
    if (!templateId) return;
    let active = true;
    const handle = setTimeout(() => {
      postForObjectUrl(`/api/v1/templates/${templateId}/preview`, {
        project_id: projectId || null,
        tour_id: tourId || null,
        hero_media_id: heroMediaId || null,
        format_id: formatId,
        overrides: Object.fromEntries(
          Object.entries(overrides).filter(([, value]) => value.trim() !== ""),
        ),
      })
        .then((url) => {
          if (!active) {
            URL.revokeObjectURL(url);
            return;
          }
          setPreviewUrl((old) => {
            if (old) URL.revokeObjectURL(old);
            return url;
          });
        })
        .catch(() => undefined);
    }, 450);
    return () => {
      active = false;
      clearTimeout(handle);
    };
  }, [templateId, projectId, tourId, heroMediaId, overrides, formatId]);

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
        hero_media_id: heroMediaId || null,
        format_id: formatId,
      };
      if (Object.keys(cleanOverrides).length > 0) body.overrides = cleanOverrides;
      const design = await api.post<{ media_file_id: string }>(
        `/api/v1/projects/${projectId}/designs/render`,
        body,
      );
      setResultMediaId(design.media_file_id);
      const designs = await api.get<DesignItem[]>(
        `/api/v1/designs?project_id=${projectId}`,
      );
      setProjectDesigns(designs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tasarım oluşturulamadı");
    } finally {
      setBusy(false);
    }
  }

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

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_400px]">
        {/* Form */}
        <section className="space-y-4 rounded-xl border border-border bg-surface p-5">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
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
                  setHeroOptions([]);
                  setHeroMediaId("");
                  setProjectDesigns([]);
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
              <span className="mb-1 block text-muted">
                Tur (fiyat/tarih/telefon otomatik dolar)
              </span>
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

            <label className="text-sm md:col-span-2">
              <span className="mb-1 block text-muted">Çıktı boyutu</span>
              <select
                value={formatId}
                onChange={(e) => setFormatId(e.target.value)}
                className={`${input} w-full`}
              >
                {formats.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name} · {f.width}×{f.height}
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
                placeholder="Boşsa tur adı"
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
              <span className="mb-1 block text-muted">Fiyat (override)</span>
              <input
                value={overrides.price_label}
                onChange={(e) => setOverrides({ ...overrides, price_label: e.target.value })}
                placeholder="Tur fiyatı otomatik"
                className={`${input} w-full`}
              />
            </label>
          </div>

          {/* Hero seçimi */}
          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-sm text-muted">
                Hero görsel (AI üretimi / yüklenen fotoğraf)
              </span>
              {heroMediaId ? (
                <button
                  type="button"
                  onClick={() => setHeroMediaId("")}
                  className="text-xs text-danger hover:underline"
                >
                  temizle
                </button>
              ) : null}
            </div>
            {!projectId ? (
              <p className="text-xs text-muted">Önce proje seç.</p>
            ) : heroOptions.length === 0 ? (
              <p className="text-xs text-muted">
                Bu projede henüz görsel yok. &quot;AI Görsel Üretimi&quot;nden üretip
                burada seçebilirsin (yoksa geçici gradyan kullanılır).
              </p>
            ) : (
              <div className="grid grid-cols-4 gap-2 sm:grid-cols-6">
                {heroOptions.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setHeroMediaId(item.id)}
                    className={`overflow-hidden rounded-lg border ${
                      heroMediaId === item.id
                        ? "border-accent ring-2 ring-accent/40"
                        : "border-border"
                    }`}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={mediaContentUrl(item.id)}
                      alt="hero"
                      className="h-16 w-full object-cover"
                    />
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="flex items-center gap-3 pt-1">
            <button
              type="button"
              onClick={generate}
              disabled={busy || !projectId || !templateId}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
            >
              {busy ? "Kaydediliyor…" : "Tasarımı Oluştur ve Kaydet"}
            </button>
            {error ? <span className="text-sm text-danger">{error}</span> : null}
          </div>
        </section>

        {/* Canlı önizleme */}
        <section className="rounded-xl border border-border bg-surface p-5">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
            Canlı Önizleme
          </h2>
          {previewUrl ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={previewUrl}
              alt="Canlı önizleme"
              className="w-full rounded-lg border border-border"
            />
          ) : (
            <div className="flex aspect-[4/5] items-center justify-center rounded-lg border border-dashed border-border text-center text-sm text-muted">
              Önizleme hazırlanıyor…
            </div>
          )}

          {resultMediaId ? (
            <div className="mt-4 rounded-lg border border-success/40 bg-surface-2 p-3 text-sm">
              <p className="text-success">Tasarım kaydedildi ✓</p>
              <a
                href={mediaContentUrl(resultMediaId)}
                target="_blank"
                rel="noreferrer"
                className="mt-1 inline-block text-xs text-accent hover:underline"
              >
                Tam boyut aç ↗
              </a>
            </div>
          ) : null}
        </section>
      </div>

      {projectDesigns.length > 0 ? (
        <section>
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted">
            Bu Projenin Tasarımları
          </h2>
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 lg:grid-cols-6">
            {projectDesigns.map((d) => (
              <a
                key={d.id}
                href={mediaContentUrl(d.media_file_id)}
                target="_blank"
                rel="noreferrer"
                className="overflow-hidden rounded-lg border border-border hover:border-accent/60"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={mediaContentUrl(d.media_file_id)}
                  alt="tasarım"
                  className="aspect-[4/5] w-full object-cover"
                />
              </a>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
