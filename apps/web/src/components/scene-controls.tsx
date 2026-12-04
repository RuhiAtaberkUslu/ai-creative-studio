"use client";

import { useEffect, useState } from "react";
import { mediaContentUrl } from "@/lib/api";
import { api } from "@/lib/client-api";

type MediaOption = { id: string; category: string; origin: string };
type Scene = { source?: string; asset_id?: string; request?: string };

const SOURCES = [
  { value: "auto", label: "Otomatik (arşiv → AI görsel)" },
  { value: "ai_image", label: "AI görsel" },
  { value: "ai_video", label: "AI video (OpenRouter)" },
  { value: "archive", label: "Arşiv (kendi medyam)" },
];

export function SceneControls({
  videoId,
  index,
  scene,
}: {
  videoId: string;
  index: number;
  scene: Scene;
}) {
  const [source, setSource] = useState(scene.source ?? "auto");
  const [assetId, setAssetId] = useState(scene.asset_id ?? "");
  const [request, setRequest] = useState(scene.request ?? "");
  const [options, setOptions] = useState<MediaOption[]>([]);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api
      .get<{ items: MediaOption[] }>("/api/v1/media?limit=100")
      .then((res) => setOptions(res.items.filter((m) => m.category === "image" || m.category === "video")))
      .catch(() => setOptions([]));
  }, []);

  async function save() {
    setBusy(true);
    setSaved(false);
    try {
      await api.patch(`/api/v1/videos/${videoId}/scenes/${index}`, {
        source,
        asset_id: source === "archive" && assetId ? assetId : null,
        request: request || null,
      });
      setSaved(true);
    } catch (err) {
      window.alert(err instanceof Error ? err.message : "Kaydedilemedi");
    } finally {
      setBusy(false);
    }
  }

  const input =
    "rounded-md border border-border bg-surface-2 px-2 py-1 text-xs outline-none focus:border-accent";

  return (
    <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-border pt-2 text-xs">
      <select value={source} onChange={(e) => setSource(e.target.value)} className={input}>
        {SOURCES.map((s) => (
          <option key={s.value} value={s.value}>
            {s.label}
          </option>
        ))}
      </select>

      {source === "archive" ? (
        <select value={assetId} onChange={(e) => setAssetId(e.target.value)} className={input}>
          <option value="">Kendi medyamdan seç…</option>
          {options.map((m) => (
            <option key={m.id} value={m.id}>
              {m.category} · {m.origin} · {m.id.slice(0, 6)}
            </option>
          ))}
        </select>
      ) : null}

      {assetId && source === "archive" ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={mediaContentUrl(assetId)}
          alt="seçili"
          className="h-8 w-8 rounded border border-border object-cover"
        />
      ) : null}

      <input
        value={request}
        onChange={(e) => setRequest(e.target.value)}
        placeholder="İstek: 'şöyle bir görsel/video istiyorum' (AI üretimi için)"
        className={`${input} min-w-64 flex-1`}
      />

      <button
        type="button"
        onClick={save}
        disabled={busy}
        className="rounded-md bg-surface-2 px-2 py-1 hover:bg-surface disabled:opacity-50"
      >
        {busy ? "…" : saved ? "Kaydedildi ✓" : "Kaydet"}
      </button>
    </div>
  );
}
