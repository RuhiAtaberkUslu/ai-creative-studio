"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/client-api";
import { mediaContentUrl } from "@/lib/api";
import { Card, PageHeader } from "@/components/ui";

type Project = { id: string; name: string };
type Tour = { id: string; name: string; destination: string | null };
type Template = { id: string; name: string };
type ProduceResult = {
  design_id: string;
  media_id: string;
  approval_id: string | null;
  hero_media_id: string | null;
  qc: string | null;
};

const FORMATS = [
  { id: "portrait", label: "Gönderi (4:5)" },
  { id: "square", label: "Kare (1:1)" },
  { id: "story", label: "Story/Reels (9:16)" },
  { id: "landscape", label: "Yatay (16:9)" },
];

export function ProduceForm() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [tours, setTours] = useState<Tour[]>([]);
  const [tourId, setTourId] = useState("");
  const [templates, setTemplates] = useState<Template[]>([]);
  const [templateId, setTemplateId] = useState("");
  const [formatId, setFormatId] = useState("portrait");
  const [extraPrompt, setExtraPrompt] = useState("");
  const [generateHero, setGenerateHero] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ProduceResult | null>(null);

  useEffect(() => {
    api
      .get<Project[]>("/api/v1/projects?limit=50")
      .then((l) => {
        setProjects(l);
        if (l[0]) setProjectId(l[0].id);
      })
      .catch(() => setProjects([]));
    api
      .get<Template[]>("/api/v1/templates")
      .then((l) => {
        setTemplates(l);
        if (l[0]) setTemplateId(l[0].id);
      })
      .catch(() => setTemplates([]));
  }, []);

  useEffect(() => {
    if (!projectId) return;
    api
      .get<Tour[]>(`/api/v1/projects/${projectId}/tours`)
      .then((l) => {
        setTours(l);
        setTourId(l[0]?.id ?? "");
      })
      .catch(() => setTours([]));
  }, [projectId]);

  async function produce() {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const r = await api.post<ProduceResult>(
        `/api/v1/produce?project_id=${projectId}`,
        {
          tour_id: tourId || null,
          template_id: templateId || null,
          format_id: formatId,
          extra_prompt: extraPrompt.trim() || null,
          generate_hero: generateHero,
          submit_for_approval: true,
        },
      );
      setResult(r);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Üretim başarısız");
    } finally {
      setBusy(false);
    }
  }

  const input =
    "w-full rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm outline-none focus:border-accent";

  return (
    <div className="space-y-6">
      <PageHeader
        title="Üretim"
        subtitle="Tur şablonunu seç, amacı ek prompt ile anlat — tasarım üretilip onaya gider."
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <div className="space-y-4">
            <label className="block">
              <span className="mb-1 block text-xs text-muted">Proje</span>
              <select value={projectId} onChange={(e) => setProjectId(e.target.value)} className={input}>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs text-muted">Tur</span>
              <select value={tourId} onChange={(e) => setTourId(e.target.value)} className={input}>
                <option value="">(tursız)</option>
                {tours.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}{t.destination ? ` · ${t.destination}` : ""}
                  </option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs text-muted">Şablon</span>
              <select value={templateId} onChange={(e) => setTemplateId(e.target.value)} className={input}>
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs text-muted">Format</span>
              <select value={formatId} onChange={(e) => setFormatId(e.target.value)} className={input}>
                {FORMATS.map((f) => (
                  <option key={f.id} value={f.id}>{f.label}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <span className="mb-1 block text-xs text-muted">
                Ek prompt — bu içeriğin amacı (Türkçe serbest)
              </span>
              <textarea
                value={extraPrompt}
                onChange={(e) => setExtraPrompt(e.target.value)}
                rows={3}
                placeholder="Örn: kış atmosferi, sıcak tonlar, erken rezervasyon vurgusu"
                className={`${input} resize-none`}
              />
            </label>
            <label className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2.5">
              <span className="text-sm">AI arka plan görseli üret</span>
              <input
                type="checkbox"
                checked={generateHero}
                onChange={(e) => setGenerateHero(e.target.checked)}
                className="h-4 w-4 accent-[var(--accent)]"
              />
            </label>
            <button
              type="button"
              onClick={() => void produce()}
              disabled={busy || !projectId}
              className="w-full rounded-lg bg-accent px-4 py-2.5 text-sm font-medium text-accent-fg transition-opacity hover:opacity-90 disabled:opacity-40"
            >
              {busy ? "Üretiliyor… (AI görsel birkaç sürebilir)" : "Üret ve onaya gönder"}
            </button>
            {error ? <p className="text-sm text-danger">{error}</p> : null}
          </div>
        </Card>

        <div className="lg:col-span-3">
          {busy ? (
            <Card className="flex h-64 items-center justify-center text-sm text-muted">
              Üretiliyor…
            </Card>
          ) : result ? (
            <Card>
              <p className="text-sm font-semibold">Üretim tamamlandı</p>
              <div className="mt-4 flex gap-4">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={mediaContentUrl(result.media_id)}
                  alt="Tasarım"
                  className="h-56 w-auto rounded-xl border border-border object-contain"
                />
                <div className="flex-1 space-y-2 text-sm">
                  <p>QC: <span className="font-medium">{result.qc ?? "—"}</span></p>
                  {result.approval_id ? (
                    <p className="text-success">Onaya gönderildi ✓</p>
                  ) : null}
                  <div className="flex gap-3 pt-2">
                    <Link
                      href={`/designs/${result.design_id}`}
                      className="rounded-lg border border-border px-3.5 py-2 text-sm hover:border-accent/50"
                    >
                      Tasarımı aç
                    </Link>
                    <Link
                      href="/approvals"
                      className="rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-accent-fg"
                    >
                      Onaylara git
                    </Link>
                  </div>
                </div>
              </div>
            </Card>
          ) : (
            <Card className="flex h-64 items-center justify-center border-dashed text-sm text-muted">
              Sonuç burada görünecek.
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
