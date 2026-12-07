"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/client-api";

type SetupResult = { brand_id: string; name: string; slug: string; website: string | null; instagram: string | null };

export function SetupWizard() {
  const [name, setName] = useState("");
  const [website, setWebsite] = useState("");
  const [instagram, setInstagram] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<SetupResult | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<SetupResult>("/api/v1/setup", {
        business_name: name,
        website: website || null,
        instagram: instagram || null,
      });
      setDone(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kaydedilemedi");
    } finally {
      setBusy(false);
    }
  }

  const field = "w-full rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm outline-none focus:border-accent";

  if (done) {
    return (
      <div className="rounded-xl border border-border bg-surface p-6">
        <p className="text-lg font-semibold">Hazır! 🎉</p>
        <p className="mt-2 text-sm text-muted">
          <span className="text-foreground">{done.name}</span> işletmesi kuruldu. Marka sesi
          taslağı oluşturuldu; Erova benzeri bir markaysa yedek ses de uygulandı.
        </p>
        <div className="mt-4 flex flex-wrap gap-3">
          <Link href="/content" className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg">
            İçerik Stüdyosu →
          </Link>
          <Link href="/brands" className="rounded-lg border border-border px-4 py-2 text-sm">
            Marka ayarları
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-xl space-y-4">
      <div className="rounded-xl border border-border bg-surface p-6">
        <label className="text-sm text-muted">İşletme adı</label>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Örn. Erova Travel" className={`${field} mt-1`} />
        <label className="mt-4 block text-sm text-muted">Web sitesi (varsa)</label>
        <input value={website} onChange={(e) => setWebsite(e.target.value)} placeholder="ornek.com" className={`${field} mt-1`} />
        <label className="mt-4 block text-sm text-muted">Instagram (varsa)</label>
        <input value={instagram} onChange={(e) => setInstagram(e.target.value)} placeholder="@hesap" className={`${field} mt-1`} />

        <p className="mt-4 text-xs text-muted">
          Bu bilgilerle marka oluşturulur ve marka sesi taslağı hazırlanır. Teknik ayar istemez.
        </p>

        <button
          type="button"
          onClick={submit}
          disabled={busy || name.trim().length === 0}
          className="mt-4 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
        >
          {busy ? "Kuruluyor…" : "Kurulumu başlat"}
        </button>
        {error ? <p className="mt-2 text-sm text-danger">{error}</p> : null}
      </div>
    </div>
  );
}
