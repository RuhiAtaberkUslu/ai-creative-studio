import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { PreviewLink } from "@/components/preview-link";
import { StudioSidebar } from "@/components/studio-sidebar";
import { Badge, Card, PageHeader, Skeleton, statusTone } from "@/components/ui";
import { mediaContentUrl, serverGet } from "@/lib/api";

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
  preview_media_id: string | null;
};

const KIND: Record<string, string> = {
  poster: "Gönderi",
  story: "Story",
  reel: "Reels",
  caption: "Metin",
  ad: "Reklam",
};

const STATUS: Record<string, { label: string; chip: string }> = {
  planned: { label: "Planlandı", chip: "bg-surface-2 text-muted" },
  draft: { label: "Taslak", chip: "bg-surface-2 text-muted" },
  in_review: { label: "Onayda", chip: "bg-warning/15 text-warning" },
  scheduled: { label: "Zamanlandı", chip: "bg-accent/20 text-accent" },
  published: { label: "Yayınlandı", chip: "bg-success/15 text-success" },
  failed: { label: "Hata", chip: "bg-danger/15 text-danger" },
};

const STATUS_LABEL: Record<string, string> = Object.fromEntries(
  Object.entries(STATUS).map(([k, v]) => [k, v.label]),
);

const WEEKDAYS = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"];
const MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];

function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function monthOf(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function parseMonth(s: string | undefined): Date {
  if (s) {
    const [y, m] = s.split("-").map(Number);
    if (y && m) return new Date(y, m - 1, 1);
  }
  return new Date(new Date().getFullYear(), new Date().getMonth(), 1);
}

function itemHref(item: CalendarItem): string | null {
  if (item.design_id) return `/designs/${item.design_id}`;
  if (item.meta?.video_id) return `/videos/${item.meta.video_id}`;
  if (item.approval_id) return "/approvals";
  return null;
}

async function CalendarGrid({ month, day }: { month: string; day: string }) {
  await connection();
  const base = parseMonth(month);
  const y = base.getFullYear();
  const m = base.getMonth();
  const first = new Date(y, m, 1);
  const last = new Date(y, m + 1, 0);
  const prevMonth = new Date(y, m - 1, 1);
  const nextMonth = new Date(y, m + 1, 1);

  let items: CalendarItem[] = [];
  try {
    items = await serverGet<CalendarItem[]>(
      `/api/v1/calendar?date_from=${iso(first)}&date_to=${iso(last)}`,
    );
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Takvim yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  const byDay = new Map<string, CalendarItem[]>();
  for (const item of items) {
    const list = byDay.get(item.scheduled_for) ?? [];
    list.push(item);
    byDay.set(item.scheduled_for, list);
  }

  const lead = (first.getDay() + 6) % 7;
  const cells: (Date | null)[] = [];
  for (let i = 0; i < lead; i += 1) cells.push(null);
  for (let d = 1; d <= last.getDate(); d += 1) cells.push(new Date(y, m, d));
  while (cells.length % 7 !== 0) cells.push(null);

  const todayIso = iso(new Date());
  const monthPrefix = monthOf(base);
  const selected = day && day.startsWith(monthPrefix) ? day : `${monthPrefix}-01`;
  const selectedItems = byDay.get(selected) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link
          href={`/calendar?month=${monthOf(prevMonth)}`}
          className="rounded-lg border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
        >
          ← {MONTHS[prevMonth.getMonth() + 1]}
        </Link>
        <span className="text-base font-semibold">
          {MONTHS[m + 1]} {y}
        </span>
        <Link
          href={`/calendar?month=${monthOf(nextMonth)}`}
          className="rounded-lg border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
        >
          {MONTHS[nextMonth.getMonth() + 1]} →
        </Link>
      </div>

      <div>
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
            const isSelected = key === selected;
            return (
              <Link
                key={i}
                href={`/calendar?month=${monthPrefix}&day=${key}`}
                className={`min-h-20 rounded-lg border p-1.5 text-left transition-colors ${
                  isSelected
                    ? "border-accent bg-accent/10"
                    : isToday
                      ? "border-accent/50 bg-surface"
                      : "border-border bg-surface hover:border-accent/40"
                }`}
              >
                <span
                  className={`text-xs ${isToday ? "font-semibold text-accent" : "text-muted"}`}
                >
                  {cell.getDate()}
                </span>
                <div className="mt-1 space-y-0.5">
                  {list.slice(0, 3).map((item) => {
                    const st = STATUS[item.status] ?? { label: item.status, chip: "bg-surface-2 text-muted" };
                    return (
                      <span
                        key={item.id}
                        className={`block truncate rounded px-1 text-[10px] ${st.chip}`}
                        title={`${KIND[item.kind] ?? item.kind} · ${st.label}`}
                      >
                        {KIND[item.kind] ?? item.kind}
                      </span>
                    );
                  })}
                  {list.length > 3 ? (
                    <span className="block px-1 text-[10px] text-muted">+{list.length - 3}</span>
                  ) : null}
                </div>
              </Link>
            );
          })}
        </div>
      </div>

      <Card>
        <h2 className="mb-4 text-sm font-semibold">
          {(() => {
            const d = new Date(`${selected}T00:00:00`);
            return `${d.getDate()} ${MONTHS[d.getMonth() + 1]} — ${
              ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"][(d.getDay() + 6) % 7]
            }`;
          })()}
          {selectedItems.length ? (
            <span className="ml-2 text-xs font-normal text-muted">
              {selectedItems.length} içerik
            </span>
          ) : null}
        </h2>
        {selectedItems.length === 0 ? (
          <p className="text-sm text-muted">Bu günde içerik yok.</p>
        ) : (
          <ul className="space-y-2">
            {selectedItems.map((item) => {
              const href = itemHref(item);
              const hasPreview = Boolean(item.design_id || item.meta?.video_id || item.approval_id);
              return (
                <li
                  key={item.id}
                  className="flex items-center gap-3 rounded-xl border border-border bg-surface-2 px-3.5 py-2.5 text-sm"
                >
                  {item.preview_media_id ? (
                    <PreviewLink
                      designId={item.design_id ?? undefined}
                      videoId={item.meta?.video_id}
                      approvalId={item.approval_id ?? undefined}
                      approvalState={item.status}
                      className="shrink-0"
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={mediaContentUrl(item.preview_media_id)}
                        alt=""
                        className="h-14 w-12 rounded-lg border border-border object-cover"
                      />
                    </PreviewLink>
                  ) : null}
                  <div className="min-w-0 flex-1">
                    <span className="font-medium">{KIND[item.kind] ?? item.kind}</span>
                    <span className="ml-2 text-xs text-muted">{item.format ?? ""}</span>
                    {item.note ? (
                      <p className="truncate text-xs text-muted">{item.note}</p>
                    ) : null}
                  </div>
                  <div className="flex shrink-0 items-center gap-3 text-xs">
                    <Badge tone={statusTone(item.status)}>
                      {STATUS_LABEL[item.status] ?? item.status}
                    </Badge>
                    {hasPreview ? (
                      <PreviewLink
                        designId={item.design_id ?? undefined}
                        videoId={item.meta?.video_id}
                        approvalId={item.approval_id ?? undefined}
                        approvalState={item.status}
                        className="text-accent hover:underline"
                      >
                        Gör
                      </PreviewLink>
                    ) : null}
                    {href ? (
                      <Link href={href} className="text-muted hover:underline">
                        tam sayfa
                      </Link>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
  );
}

export default async function CalendarPage(props: PageProps<"/calendar">) {
  const searchParams = await props.searchParams;
  const month = typeof searchParams.month === "string" ? searchParams.month : undefined;
  const day = typeof searchParams.day === "string" ? searchParams.day : "";

  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/calendar" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Takvim"
          subtitle="Aylık içerik takvimi — bir güne tıkla, o günün içeriklerini gör."
          action={
            <Link
              href="/chat"
              className="rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-accent-fg"
            >
              Asistana git
            </Link>
          }
        />
        <Suspense fallback={<Skeleton className="h-96" />}>
          <CalendarGrid month={month ?? ""} day={day} />
        </Suspense>
      </main>
    </div>
  );
}
