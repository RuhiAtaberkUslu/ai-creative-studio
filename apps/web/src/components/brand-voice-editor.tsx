"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/client-api";

type Voice = {
  tone: string | null;
  summary: string | null;
  do_list: string[];
  dont_list: string[];
  status: string;
};

function linesToText(list: string[]): string {
  return (list ?? []).join("\n");
}

export function BrandVoiceEditor({ brandId }: { brandId: string }) {
  const router = useRouter();
  const [voice, setVoice] = useState<Voice | null>(null);
  const [tone, setTone] = useState("");
  const [summary, setSummary] = useState("");
  const [doText, setDoText] = useState("");
  const [dontText, setDontText] = useState("");
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<Voice>(`/api/v1/brands/${brandId}/voice`)
      .then((v) => {
        setVoice(v);
        setTone(v.tone ?? "");
        setSummary(v.summary ?? "");
        setDoText(linesToText(v.do_list));
        setDontText(linesToText(v.dont_list));
      })
      .catch(() => setVoice(null));
  }, [brandId]);

  async function save(status?: string) {
    setBusy(true);
    setSaved(false);
    setError(null);
    try {
      const updated = await api.patch<Voice>(`/api/v1/brands/${brandId}/voice`, {
        tone,
        summary,
        do_list: doText.split("\n").map((s) => s.trim()).filter(Boolean),
        dont_list: dontText.split("\n").map((s) => s.trim()).filter(Boolean),
        status: status ?? voice?.status ?? "draft",
      });
      setVoice(updated);
      setSaved(true);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kaydedilemedi");
    } finally {
      setBusy(false);
    }
  }

  const field =
    "w-full rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm outline-none focus:border-accent";
  const approved = voice?.status === "approved";

  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">
          Marka sesi (kimlik)
        </h2>
        {voice ? (
          <span className={approved ? "text-xs text-success" : "text-xs text-warning"}>
            {approved ? "Onaylı — üretimde kullanılıyor" : "Taslak — üretime girmez"}
          </span>
        ) : null}
      </div>
      <p className="mt-1 text-sm text-muted">
        AI&apos;nın çıkardığı kimliği gözden geçir. <b>Onayla</b> deyince metin/plan üretiminde
        kullanılır; <b>Taslak</b> kalırsa yalnızca burada durur.
      </p>

      <div className="mt-4 space-y-3">
        <div>
          <label className="text-xs text-muted">Ton</label>
          <input value={tone} onChange={(e) => setTone(e.target.value)} className={`${field} mt-1`} />
        </div>
        <div>
          <label className="text-xs text-muted">Özet</label>
          <textarea
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            rows={3}
            className={`${field} mt-1`}
          />
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          <div>
            <label className="text-xs text-muted">Yap (her satır bir madde)</label>
            <textarea
              value={doText}
              onChange={(e) => setDoText(e.target.value)}
              rows={4}
              className={`${field} mt-1`}
            />
          </div>
          <div>
            <label className="text-xs text-muted">Yapma (her satır bir madde)</label>
            <textarea
              value={dontText}
              onChange={(e) => setDontText(e.target.value)}
              rows={4}
              className={`${field} mt-1`}
            />
          </div>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => save()}
          disabled={busy || !voice}
          className="rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2 disabled:opacity-50"
        >
          Kaydet (taslak)
        </button>
        <button
          type="button"
          onClick={() => save("approved")}
          disabled={busy || !voice}
          className="rounded-lg bg-success px-3 py-2 text-sm font-medium text-black disabled:opacity-50"
        >
          Onayla
        </button>
        {approved ? (
          <button
            type="button"
            onClick={() => save("draft")}
            disabled={busy || !voice}
            className="rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2 disabled:opacity-50"
          >
            Taslağa al
          </button>
        ) : null}
        {saved ? <span className="text-xs text-success">Kaydedildi ✓</span> : null}
        {error ? <span className="text-xs text-danger">{error}</span> : null}
      </div>
    </section>
  );
}
