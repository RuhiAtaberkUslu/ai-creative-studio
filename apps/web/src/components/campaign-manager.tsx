"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/client-api";
import { waitForJob } from "@/lib/jobs";

export type Campaign = {
  id: string;
  name: string;
  status: string;
  objective: string | null;
  tour_id: string | null;
};

export type TourOption = { id: string; name: string };

type Brief = {
  campaign_summary: string;
  key_message: string;
  target_audience: { segments: string[]; insights: string[] };
  concepts: { title: string; description: string; visual_direction: string }[];
  slogans: string[];
  ad_copy: { short: string; medium: string; long: string };
  hashtags: string[];
  visual_ideas: string[];
  cta: string;
};

const STATUS_LABEL: Record<string, string> = {
  draft: "Taslak",
  generating: "Üretiliyor",
  review: "İnceleme",
  ready: "Hazır",
  approved: "Onaylı",
};

function BriefView({ brief }: { brief: Brief }) {
  return (
    <div className="mt-3 space-y-3 rounded-lg border border-border bg-background p-3 text-sm">
      <div>
        <p className="text-xs uppercase tracking-wide text-muted">Ana mesaj</p>
        <p>{brief.key_message}</p>
      </div>
      <div>
        <p className="text-xs uppercase tracking-wide text-muted">Sloganlar</p>
        <ul className="list-inside list-disc">
          {brief.slogans.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      </div>
      <div>
        <p className="text-xs uppercase tracking-wide text-muted">Konseptler</p>
        <ul className="space-y-1">
          {brief.concepts.map((c) => (
            <li key={c.title}>
              <span className="font-medium">{c.title}</span> — {c.description}
            </li>
          ))}
        </ul>
      </div>
      <div>
        <p className="text-xs uppercase tracking-wide text-muted">Kısa reklam metni</p>
        <p>{brief.ad_copy.short}</p>
      </div>
      <div className="flex flex-wrap gap-1">
        {brief.hashtags.map((h) => (
          <span key={h} className="rounded-full border border-border px-2 py-0.5 text-[11px] text-muted">
            {h}
          </span>
        ))}
      </div>
    </div>
  );
}

function CampaignRow({
  projectId,
  campaign,
}: {
  projectId: string;
  campaign: Campaign;
}) {
  const router = useRouter();
  const [brief, setBrief] = useState<Brief | null>(null);
  const [open, setOpen] = useState(false);
  const [caption, setCaption] = useState<string | null>(null);
  const [captionOpen, setCaptionOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const base = `/api/v1/projects/${projectId}/campaigns/${campaign.id}/brief`;

  async function generate() {
    setBusy(true);
    setError(null);
    setProgress("Kuyruğa alındı");
    try {
      const { job_id } = await api.post<{ job_id: string }>(base);
      await waitForJob(job_id, (job) =>
        setProgress(`${job.stage ?? job.status} · ${job.progress}%`),
      );
      const data = await api.get<Brief>(base);
      setBrief(data);
      setOpen(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Brief üretilemedi");
    } finally {
      setBusy(false);
      setProgress(null);
    }
  }

  async function toggle() {
    if (open) {
      setOpen(false);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const data = await api.get<Brief>(base);
      if (Object.keys(data).length === 0) {
        setError("Bu kampanya için henüz brief üretilmemiş.");
        setOpen(false);
      } else {
        setBrief(data);
        setOpen(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Brief yüklenemedi");
    } finally {
      setBusy(false);
    }
  }

  async function toggleCaption() {
    if (captionOpen) {
      setCaptionOpen(false);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const data = await api.get<{ caption: string }>(
        `/api/v1/projects/${projectId}/campaigns/${campaign.id}/caption`,
      );
      setCaption(data.caption);
      setCaptionOpen(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Metin yüklenemedi");
    } finally {
      setBusy(false);
    }
  }

  async function oneClick() {
    setBusy(true);
    setError(null);
    setProgress("Kuyruğa alındı");
    try {
      const { job_id } = await api.post<{ job_id: string }>(
        `/api/v1/projects/${projectId}/campaigns/${campaign.id}/one-click`,
        { formats: ["portrait", "story"], generate_hero: true },
      );
      await waitForJob(job_id, (job) =>
        setProgress(`${job.stage ?? job.status} · ${job.progress}%`),
      );
      const [briefData, captionData] = await Promise.all([
        api.get<Brief>(base),
        api.get<{ caption: string }>(
          `/api/v1/projects/${projectId}/campaigns/${campaign.id}/caption`,
        ),
      ]);
      setBrief(briefData);
      setOpen(true);
      setCaption(captionData.caption);
      setCaptionOpen(true);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kampanya üretilemedi");
    } finally {
      setBusy(false);
      setProgress(null);
    }
  }

  async function storyboard() {
    setBusy(true);
    setError(null);
    setProgress("Kuyruğa alındı");
    try {
      const { job_id } = await api.post<{ job_id: string }>(
        `/api/v1/projects/${projectId}/videos/storyboard`,
        { campaign_id: campaign.id },
      );
      await waitForJob(job_id, (job) =>
        setProgress(`${job.stage ?? job.status} · ${job.progress}%`),
      );
      router.push("/videos");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Storyboard üretilemedi");
    } finally {
      setBusy(false);
      setProgress(null);
    }
  }

  return (
    <li className="rounded-lg border border-border bg-surface-2 p-3">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-medium">{campaign.name}</p>
          <p className="text-xs text-muted">
            {STATUS_LABEL[campaign.status] ?? campaign.status}
            {campaign.objective ? ` · ${campaign.objective}` : ""}
          </p>
        </div>
        <div className="flex shrink-0 gap-2 text-xs">
          <button
            type="button"
            onClick={oneClick}
            disabled={busy}
            className="rounded-md bg-warning px-3 py-1.5 font-medium text-black disabled:opacity-50"
          >
            {busy ? "…" : "Tek Tıkla"}
          </button>
          <button
            type="button"
            onClick={storyboard}
            disabled={busy}
            className="rounded-md border border-border px-3 py-1.5 hover:bg-surface disabled:opacity-50"
          >
            Storyboard
          </button>
          <button
            type="button"
            onClick={generate}
            disabled={busy}
            className="rounded-md bg-accent px-3 py-1.5 font-medium text-accent-fg disabled:opacity-50"
          >
            {busy ? "…" : brief ? "Yeniden Üret" : "Brief Üret"}
          </button>
          <button
            type="button"
            onClick={toggle}
            disabled={busy}
            className="rounded-md border border-border px-3 py-1.5 hover:bg-surface disabled:opacity-50"
          >
            {open ? "Gizle" : "Göster"}
          </button>
          <button
            type="button"
            onClick={toggleCaption}
            disabled={busy}
            className="rounded-md border border-border px-3 py-1.5 hover:bg-surface disabled:opacity-50"
          >
            {captionOpen ? "Metni gizle" : "Paylaşım metni"}
          </button>
        </div>
      </div>
      {progress ? <p className="mt-2 text-xs text-accent">{progress}</p> : null}
      {error ? <p className="mt-2 text-xs text-danger">{error}</p> : null}
      {open && brief ? <BriefView brief={brief} /> : null}
      {captionOpen && caption ? (
        <div className="mt-3 rounded-lg border border-border bg-background p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs uppercase tracking-wide text-muted">
              Paylaşım metni
            </span>
            <button
              type="button"
              onClick={() => navigator.clipboard?.writeText(caption)}
              className="text-xs text-accent hover:underline"
            >
              Kopyala
            </button>
          </div>
          <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">
            {caption}
          </pre>
        </div>
      ) : null}
    </li>
  );
}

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
            <CampaignRow key={campaign.id} projectId={projectId} campaign={campaign} />
          ))}
        </ul>
      )}
    </section>
  );
}
