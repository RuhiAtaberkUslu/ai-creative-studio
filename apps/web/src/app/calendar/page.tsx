import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { CalendarBoard, type CalItem, type LibItem } from "@/components/calendar-board";
import { Card, CardTitle, PageHeader, Skeleton } from "@/components/ui";
import { StudioSidebar } from "@/components/studio-sidebar";
import { serverGet } from "@/lib/api";

const MONTHS = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];

function monthLabel(year: number, month: number): string {
  return `${MONTHS[month + 1]} ${year}`;
}

function parseMonth(s: string | undefined): Date {
  if (s) {
    const [y, m] = s.split("-").map(Number);
    if (y && m) return new Date(y, m - 1, 1);
  }
  return new Date(new Date().getFullYear(), new Date().getMonth(), 1);
}

function iso(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function monthOf(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

async function CalendarData({ month }: { month: string | undefined }) {
  await connection();
  const base = parseMonth(month);
  const y = base.getFullYear();
  const m = base.getMonth();
  const first = new Date(y, m, 1);
  const last = new Date(y, m + 1, 0);

  const [items, projects, designs] = await Promise.all([
    serverGet<CalItem[]>(`/api/v1/calendar?date_from=${iso(first)}&date_to=${iso(last)}`).catch(() => [] as CalItem[]),
    serverGet<{ id: string }[]>("/api/v1/projects?limit=1").catch(() => [] as { id: string }[]),
    serverGet<{ id: string; media_file_id: string; kind: string }[]>("/api/v1/designs?limit=12").catch(
      () => [] as { id: string; media_file_id: string; kind: string }[],
    ),
  ]);

  const library: LibItem[] = designs.map((d) => ({
    id: d.id,
    media_id: d.media_file_id,
    kind: d.kind,
  }));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link
          href={`/calendar?month=${monthOf(new Date(y, m - 1, 1))}`}
          className="rounded-lg border border-border px-3 py-1.5 text-sm hover:border-accent/50"
        >
          ← {monthLabel(y, m - 1)}
        </Link>
        <span className="text-base font-semibold">{monthLabel(y, m)}</span>
        <Link
          href={`/calendar?month=${monthOf(new Date(y, m + 1, 1))}`}
          className="rounded-lg border border-border px-3 py-1.5 text-sm hover:border-accent/50"
        >
          {monthLabel(y, m + 1)} →
        </Link>
      </div>

      <CalendarBoard
        year={y}
        month={m}
        items={items}
        library={library}
        projectId={projects[0]?.id ?? ""}
      />

      <Card>
        <CardTitle>Planlama nasıl yapılır?</CardTitle>
        <ul className="list-disc space-y-1 pl-5 text-sm text-muted marker:text-muted">
          <li>Takvimdeki bir öğeyi tutup başka güne bırakarak taşı.</li>
          <li>Sağdaki kitaplıktan bir tasarımı tutup güne bırak — o güne planlanır.</li>
          <li>Yayın, onay akışından yönetilir: içerik onaylanıp zamanlanınca takvimde görünür.</li>
        </ul>
      </Card>
    </div>
  );
}

export default async function CalendarPage(props: PageProps<"/calendar">) {
  const searchParams = await props.searchParams;
  const month = typeof searchParams.month === "string" ? searchParams.month : undefined;

  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/calendar" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Takvim"
          subtitle="Planlamayı sen yap: öğeleri sürükle, kitaplıktan gün bırak."
        />
        <Suspense fallback={<Skeleton className="h-96" />}>
          <CalendarData month={month} />
        </Suspense>
      </main>
    </div>
  );
}
