"use client";

import { useState } from "react";
import { api } from "@/lib/client-api";

export type ColorEntry = { name: string; hex: string };

export type FontEntry = { name: string; role?: string | null };

export type Guideline = {
  colors: ColorEntry[];
  fonts: FontEntry[];
  logo_rules: string | null;
  typography_rules: string | null;
  tone_of_voice: string | null;
};

export function GuidelineEditor({
  brandId,
  initial,
}: {
  brandId: string;
  initial: Guideline;
}) {
  const [colors, setColors] = useState<ColorEntry[]>(initial.colors);
  const [fonts, setFonts] = useState<FontEntry[]>(initial.fonts);
  const [logoRules, setLogoRules] = useState(initial.logo_rules ?? "");
  const [typographyRules, setTypographyRules] = useState(
    initial.typography_rules ?? "",
  );
  const [tone, setTone] = useState(initial.tone_of_voice ?? "");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setBusy(true);
    setMessage(null);
    setError(null);
    try {
      await api.put(`/api/v1/brands/${brandId}/guideline`, {
        colors,
        fonts,
        logo_rules: logoRules || null,
        typography_rules: typographyRules || null,
        tone_of_voice: tone || null,
      });
      setMessage("Rehber kaydedildi.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kaydedilemedi");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
        Marka Rehberi
      </h2>

      {/* Renk paleti */}
      <div className="mb-6">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-sm font-medium">Renk Paleti</h3>
          <button
            type="button"
            onClick={() => setColors([...colors, { name: "Yeni renk", hex: "#000000" }])}
            className="rounded-md border border-border px-2 py-1 text-xs hover:bg-surface-2"
          >
            + Renk ekle
          </button>
        </div>
        {colors.length === 0 ? (
          <p className="text-xs text-muted">Henüz renk yok.</p>
        ) : (
          <ul className="space-y-2">
            {colors.map((color, index) => (
              <li key={index} className="flex items-center gap-2">
                <input
                  type="color"
                  value={color.hex}
                  onChange={(e) =>
                    setColors(
                      colors.map((c, i) =>
                        i === index ? { ...c, hex: e.target.value } : c,
                      ),
                    )
                  }
                  className="h-8 w-10 rounded border border-border bg-surface-2"
                />
                <input
                  value={color.name}
                  onChange={(e) =>
                    setColors(
                      colors.map((c, i) =>
                        i === index ? { ...c, name: e.target.value } : c,
                      ),
                    )
                  }
                  className="flex-1 rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm"
                />
                <input
                  value={color.hex}
                  onChange={(e) =>
                    setColors(
                      colors.map((c, i) =>
                        i === index ? { ...c, hex: e.target.value } : c,
                      ),
                    )
                  }
                  className="w-28 rounded-lg border border-border bg-surface-2 px-2 py-1.5 font-mono text-xs"
                />
                <button
                  type="button"
                  onClick={() => setColors(colors.filter((_, i) => i !== index))}
                  className="text-xs text-danger hover:underline"
                >
                  sil
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Fontlar */}
      <div className="mb-6">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-sm font-medium">Tipografi</h3>
          <button
            type="button"
            onClick={() => setFonts([...fonts, { name: "Yeni font", role: "" }])}
            className="rounded-md border border-border px-2 py-1 text-xs hover:bg-surface-2"
          >
            + Font ekle
          </button>
        </div>
        {fonts.length === 0 ? (
          <p className="text-xs text-muted">Henüz font yok.</p>
        ) : (
          <ul className="space-y-2">
            {fonts.map((font, index) => (
              <li key={index} className="flex items-center gap-2">
                <input
                  value={font.name}
                  onChange={(e) =>
                    setFonts(
                      fonts.map((f, i) =>
                        i === index ? { ...f, name: e.target.value } : f,
                      ),
                    )
                  }
                  className="flex-1 rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm"
                />
                <input
                  value={font.role ?? ""}
                  placeholder="rol (başlık/gövde)"
                  onChange={(e) =>
                    setFonts(
                      fonts.map((f, i) =>
                        i === index ? { ...f, role: e.target.value } : f,
                      ),
                    )
                  }
                  className="w-40 rounded-lg border border-border bg-surface-2 px-2 py-1.5 text-sm"
                />
                <button
                  type="button"
                  onClick={() => setFonts(fonts.filter((_, i) => i !== index))}
                  className="text-xs text-danger hover:underline"
                >
                  sil
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <label className="text-sm">
          <span className="mb-1 block text-muted">Logo kuralları</span>
          <textarea
            value={logoRules}
            onChange={(e) => setLogoRules(e.target.value)}
            rows={3}
            className="w-full rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm"
          />
        </label>
        <label className="text-sm">
          <span className="mb-1 block text-muted">Tipografi kuralları</span>
          <textarea
            value={typographyRules}
            onChange={(e) => setTypographyRules(e.target.value)}
            rows={3}
            className="w-full rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm"
          />
        </label>
      </div>

      <label className="mt-4 block text-sm">
        <span className="mb-1 block text-muted">Marka tonu (tone of voice)</span>
        <textarea
          value={tone}
          onChange={(e) => setTone(e.target.value)}
          rows={2}
          className="w-full rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm"
        />
      </label>

      <div className="mt-4 flex items-center gap-3">
        <button
          type="button"
          onClick={save}
          disabled={busy}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
        >
          {busy ? "Kaydediliyor…" : "Rehberi Kaydet"}
        </button>
        {message ? <span className="text-sm text-success">{message}</span> : null}
        {error ? <span className="text-sm text-danger">{error}</span> : null}
      </div>
    </section>
  );
}
