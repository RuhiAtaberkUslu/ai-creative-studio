"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/client-api";
import { mediaContentUrl } from "@/lib/api";

export type CalItem = {
  id: string;
  kind: string;
  format: string | null;
  scheduled_for: string;
  status: string;
  note: string | null;
  design_id: string | null;
  preview_media_id: string | null;
};

export type LibItem = { id: string; media_id: string; kind: string };

const KIND_LABEL: Record<string, string> = {
  poster: "Gönderi",
  story: "Story",
  reel: "Reels",
  caption: "Metin",
  ad: "Reklam",
};

const WEEKDAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"];
const MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];

const STATUS_CHIP: Record<string, string> = {
  planned: "bg-surface-2 text-muted",
  in_review: "bg-warning/15 text-warning",
  scheduled: "bg-accent/20 text-accent",
  published: "bg-success/15 text-success",
  failed: "bg-danger/15 text-danger",
};

function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function CalendarBoard({
  year,
  month,
  items,
  library,
  projectId,
}: {
  year: number;
  month: number; // 0-based
  items: CalItem[];
  library: LibItem[];
  projectId: string;
}) {
  const router = useRouter();
  const [dragItem, setDragItem] = useState<CalItem | null>(null);
  const [dragLib, setDragLib] = useState<LibItem | null>(null);
  const [dropDay, setDropDay] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const byDay = new Map<string, CalItem[]>();
  for (const it of items) {
    const l = byDay.get(it.scheduled_for) ?? [];
    l.push(it);
    byDay.set(it.scheduled_for, l);
  }

  const first = new Date(year, month, 1);
  const last = new Date(year, month + 1, 0);
  const lead = (first.getDay() + 6) % 7;
  const cells: (Date | null)[] = [];
  for (let i = 0; i < lead; i += 1) cells.push(null);
  for (let d = 1; d <= last.getDate(); d += 1) cells.push(new Date(year, month, d));
  while (cells.length % 7 !== 0) cells.push(null);
  const todayIso = iso(new Date());

  async function move(item: CalItem, date: string) {
    try {
      await api.patch(`/api/v1/calendar/${item.id}`, { scheduled_for: date });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Taşınamadı");
    }
  }

  async function dropLib(lib: LibItem, date: string) {
    try {
      await api.post("/api/v1/calendar", {
        project_id: projectId,
        kind: lib.kind === "post" ? "poster" : lib.kind,
        scheduled_for: date,
        design_id: lib.id,
      });
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Eklenemedi");
    }
  }

  function onDrop(date: string) {
    setError(null);
    if (dragItem) void move(dragItem, date);
    else if (dragLib) void dropLib(dragLib, date);
    setDragItem(null);
    setDragLib(null);
    setDropDay(null);
  }

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-4">
      {error ? (
        <p className="col-span-full text-sm text-danger">{error}</p>
      ) : null}

      <div className="xl:col-span-3">
        <div className="grid grid-cols-7 gap-1 pb-1 text-center text-[11px] uppercase tracking-wide text-muted">
          {WEEKDAYS.map((w) => (
            <span key={w}>{w}</span>
          ))}
        </div>
        <div className="grid grid-cols-7 gap-1">
          {cells.map((cell, i) => {
            if (!cell) return <div key={i} className="min-h-20 rounded-lg" />;
            const key = iso(cell);
            const list = byDay.get(key) ?? [];
            const isToday = key === todayIso;
            const isDrop = dropDay === key;
            return (
              <div
                key={i}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDropDay(key);
                }}
                onDragLeave={() => setDropDay((d) => (d === key ? null : d))}
                onDrop={() => onDrop(key)}
                className={`min-h-20 rounded-lg border p-1.5 text-left transition-colors ${
                  isDrop
                    ? "border-accent bg-accent/10"
                    : isToday
                      ? "border-accent/50 bg-surface"
                      : "border-border bg-surface"
                }`}
              >
                <span className={`text-xs ${isToday ? "font-semibold text-accent" : "text-muted"}`}>
                  {cell.getDate()}
                </span>
                <div className="mt-1 space-y-0.5">
                  {list.slice(0, 3).map((item) => (
                    <span
                      key={item.id}
                      draggable
                      onDragStart={() => setDragItem(item)}
                      onDragEnd={() => setDragItem(null)}
                      title={`${KIND_LABEL[item.kind] ?? item.kind} — taşımak için sürükle`}
                      className={`block cursor-grab truncate rounded px-1 text-[10px] ${
                        STATUS_CHIP[item.status] ?? "bg-surface-2 text-muted"
                      } ${dragItem?.id === item.id ? "opacity-40" : ""}`}
                    >
                      {KIND_LABEL[item.kind] ?? item.kind}
                    </span>
                  ))}
                  {list.length > 3 ? (
                    <span className="block px-1 text-[10px] text-muted">+{list.length - 3}</span>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <aside className="rounded-2xl border border-border bg-surface p-4">
        <p className="text-sm font-semibold">Kitaplık</p>
        <p className="mt-0.5 text-xs text-muted">
          Tasarımı tut, takvimdeki güne bırak.
        </p>
        <div className="mt-3 grid grid-cols-3 gap-2 xl:grid-cols-2">
          {library.length === 0 ? (
            <p className="col-span-full text-xs text-muted">Tasarım yok.</p>
          ) : (
            library.slice(0, 12).map((lib) => (
              <div
                key={lib.id}
                draggable
                onDragStart={() => setDragLib(lib)}
                onDragEnd={() => setDragLib(null)}
                title="Takvime bırakmak için sürükle"
                className={`cursor-grab overflow-hidden rounded-lg border border-border ${
                  dragLib?.id === lib.id ? "opacity-40" : ""
                }`}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={mediaContentUrl(lib.media_id)}
                  alt=""
                  className="h-20 w-full object-cover"
                  onError={(e) => {
                    (e.currentTarget as HTMLImageElement).style.display = "none";
                  }}
                />
              </div>
            ))
          )}
        </div>
      </aside>
    </div>
  );
}

export function monthLabel(year: number, month: number): string {
  return `${MONTHS[month + 1]} ${year}`;
}
