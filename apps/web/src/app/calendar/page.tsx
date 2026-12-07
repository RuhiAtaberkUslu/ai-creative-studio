import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { StudioSidebar } from "@/components/studio-sidebar";
import { serverGet } from "@/lib/api";

type CalendarItem = {
  id: string;
  kind: string;
  format: string | null;
  scheduled_for: string;
  status: string;
  note: string | null;
  design_id: string | null;
  approval_id: string | null;
  meta: { video_id?: string } | null;
};

const KIND: Record<string, string> = {
  poster: "Gönderi",
  story: "Story",
  reel: "Reels",
  caption: "Metin",
  ad: "Reklam",
};

const STATUS: Record<string, { label: string; className: string }> = {
  planned: { label: "Planlandı", className: "text-muted" },
  draft: { label: "Taslak", className: "text-muted" },
  in_review: { label: "Onayda", className: "text-warning" },
  scheduled: { label: "Zamanlandı", className: "text-accent" },
  published: { label: "Yayınlandı", className: "text-success" },
  failed: { label: "Hata", className: "text-danger" },
};

const DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"];
const MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];

function iso(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function startOfWeek(d: Date): Date {
  const s = new Date(d);
  const shift = (s.getDay() + 6) % 7; // Pazartesi başı
  s.setDate(s.getDate() - shift);
  s.setHours(0, 0, 0, 0);
  return s;
}

function fmtDay(isoDate: string): { weekday: string; label: string } {
  const d = new Date(`${isoDate}T00:00:00`);
  const idx = (d.getDay() + 6) % 7;
  return { weekday: DAYS[idx], label: `${d.getDate()} ${MONTHS[d.getMonth() + 1]}` };
}

function itemHref(item: CalendarItem): string | null {
  if (item.design_id) return `/designs/${item.design_id}`;
  if (item.meta?.video_id) return `/videos/${item.meta.video_id}`;
  if (item.approval_id) return "/approvals";
  return null;
}

function ItemRow({ item }: { item: CalendarItem }) {
  const status = STATUS[item.status] ?? { label: item.status, className: "text-muted" };
  const href = itemHref(item);
  return (
    <li className="flex items-center justify-between rounded-lg border border-border bg-surface px-3 py-2 text-sm">
      <div className="min-w-0">
        <span className="font-medium">{KIND[item.kind] ?? item.kind}</span>
        <span className="ml-2 text-xs text-muted">{item.format ?? ""}</span>
        {item.note ? <p className="truncate text-xs text-muted">{item.note}</p> : null}
      </div>
      <div className="flex shrink-0 items-center gap-3 text-xs">
        <span className={status.className}>{status.label}</span>
        {href ? (
          <Link href={href} className="text-accent hover:underline">
            aç
          </Link>
        ) : null}
      </div>
    </li>
  );
}

async function CalendarWeek({ from }: { from: string }) {
  await connection();
  const start = startOfWeek(new Date(`${from}T00:00:00`));
  const end = new Date(start);
  end.setDate(start.getDate() + 6);
  const prev = new Date(start);
  prev.setDate(start.getDate() - 7);
  const next = new Date(start);
  next.setDate(start.getDate() + 7);

  let items: CalendarItem[] = [];
  try {
    items = await serverGet<CalendarItem[]>(
      `/api/v1/calendar?date_from=${iso(start)}&date_to=${iso(end)}`,
    );
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Takvim yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  const byDay = new Map<string, CalendarItem[]>();
  for (let i = 0; i < 7; i += 1) {
    const d = new Date(start);
    d.setDate(start.getDate() + i);
    byDay.set(iso(d), []);
  }
  for (const item of items) {
    const list = byDay.get(item.scheduled_for);
    if (list) list.push(item);
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <Link
          href={`/calendar?from=${iso(prev)}`}
          className="rounded-lg border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
        >
          ← Önceki hafta
        </Link>
        <span className="text-sm text-muted">
          {fmtDay(iso(start)).label} – {fmtDay(iso(end)).label} ·{" "}
          {items.length} içerik
        </span>
        <Link
          href={`/calendar?from=${iso(next)}`}
          className="rounded-lg border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
        >
          Sonraki hafta →
        </Link>
      </div>

      <div className="space-y-4">
        {[...byDay.entries()].map(([day, list]) => {
          const { weekday, label } = fmtDay(day);
          return (
            <section key={day}>
              <div className="mb-2 flex items-center gap-2">
                <h2 className="text-sm font-semibold">{weekday}</h2>
                <span className="text-xs text-muted">{label}</span>
                {list.length > 0 ? (
                  <span className="rounded-full bg-surface-2 px-2 py-0.5 text-[11px] text-muted">
                    {list.length}
                  </span>
                ) : null}
              </div>
              {list.length === 0 ? (
                <p className="rounded-lg border border-dashed border-border/70 px-3 py-2 text-xs text-muted/70">
                  içerik yok
                </p>
              ) : (
                <ul className="space-y-2">
                  {list.map((item) => (
                    <ItemRow key={item.id} item={item} />
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}

export default async function CalendarPage(props: PageProps<"/calendar">) {
  const searchParams = await props.searchParams;
  const from = typeof searchParams.from === "string" ? searchParams.from : iso(new Date());

  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/calendar" />
      <main className="flex-1 p-8">
        <header className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold">Takvim</h1>
            <p className="mt-1 text-sm text-muted">
              Haftalık içerik ajandası. Plan oluşturunca takvim kendini doldurur.
            </p>
          </div>
          <Link
            href="/content"
            className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-fg"
          >
            İçerik Stüdyosu →
          </Link>
        </header>
        <Suspense fallback={<div className="h-40 animate-pulse rounded-xl bg-surface" />}>
          <CalendarWeek from={from} />
        </Suspense>
      </main>
    </div>
  );
}
