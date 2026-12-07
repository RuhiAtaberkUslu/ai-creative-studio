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
  source: string;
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

const DAYS = ["Pazar", "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi"];
const MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];

function fmtDay(iso: string): string {
  const d = new Date(`${iso}T00:00:00`);
  return `${d.getDate()} ${MONTHS[d.getMonth() + 1]} ${DAYS[d.getDay()]}`;
}

function ItemRow({ item }: { item: CalendarItem }) {
  const status = STATUS[item.status] ?? { label: item.status, className: "text-muted" };
  const href = item.design_id
    ? `/designs/${item.design_id}`
    : item.approval_id
      ? "/approvals"
      : null;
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

async function CalendarList() {
  await connection();
  let items: CalendarItem[] = [];
  try {
    items = await serverGet<CalendarItem[]>("/api/v1/calendar");
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Takvim yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  if (items.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
        Takvim boş.{" "}
        <Link href="/content" className="text-accent hover:underline">
          İçerik Stüdyosu
        </Link>
        &apos;ndan bir plan oluştur; takvim kendini doldurur.
      </p>
    );
  }

  const byDay = new Map<string, CalendarItem[]>();
  for (const item of items) {
    const list = byDay.get(item.scheduled_for) ?? [];
    list.push(item);
    byDay.set(item.scheduled_for, list);
  }
  const days = [...byDay.keys()].sort();

  return (
    <div className="space-y-5">
      {days.map((day) => (
        <section key={day}>
          <h2 className="mb-2 text-sm font-semibold tracking-wide text-muted">{fmtDay(day)}</h2>
          <ul className="space-y-2">
            {byDay.get(day)!.map((item) => (
              <ItemRow key={item.id} item={item} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export default function CalendarPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/calendar" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Takvim</h1>
          <p className="mt-1 text-sm text-muted">
            Bu haftanın içerik planı. Plan oluşturunca takvim kendini doldurur.
          </p>
        </header>
        <Suspense fallback={<div className="h-40 animate-pulse rounded-xl bg-surface" />}>
          <CalendarList />
        </Suspense>
      </main>
    </div>
  );
}
