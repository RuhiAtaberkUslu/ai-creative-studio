import { Suspense } from "react";
import { connection } from "next/server";
import { AnalyticsRefresh } from "@/components/analytics-refresh";
import { StudioSidebar } from "@/components/studio-sidebar";
import { mediaContentUrl, serverGet } from "@/lib/api";

type Snapshot = {
  id: string;
  platform: string;
  post_url: string | null;
  platform_post_id: string | null;
  source: string | null;
  collected_at: string | null;
  metrics: Record<string, number | string | null>;
};

type ApprovalAnalytics = {
  approval_id: string;
  request_id: string | null;
  snapshots: Snapshot[];
};

type Approval = {
  id: string;
  subject_type: string;
  subject_id: string;
  subject_label: string | null;
  subject_media_id: string | null;
  published_at: string | null;
};

type Summary = { raw: Record<string, unknown> };

const METRIC_FIELDS: { key: string; label: string }[] = [
  { key: "likes", label: "Beğeni" },
  { key: "comments", label: "Yorum" },
  { key: "reach", label: "Erişim" },
  { key: "views", label: "Görüntüleme" },
  { key: "impressions", label: "Gösterim" },
  { key: "saves", label: "Kaydetme" },
  { key: "shares", label: "Paylaşım" },
  { key: "total_interactions", label: "Etkileşim" },
  { key: "profile_visits", label: "Profil ziyareti" },
];

function fmt(value: unknown): string {
  return typeof value === "number" ? value.toLocaleString("tr-TR") : "—";
}

function MetricGrid({ metrics }: { metrics: Record<string, unknown> }) {
  return (
    <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-5">
      {METRIC_FIELDS.map(({ key, label }) => (
        <div key={key} className="rounded-lg border border-border bg-surface-2 px-2 py-1.5">
          <p className="text-[10px] uppercase tracking-wide text-muted">{label}</p>
          <p className="text-sm font-semibold">{fmt(metrics[key])}</p>
        </div>
      ))}
    </div>
  );
}

function SummaryCard({ summary }: { summary: Summary | null }) {
  if (summary === null) {
    return (
      <div className="rounded-xl border border-dashed border-border bg-surface p-4 text-sm text-muted">
        Hesap özeti alınamadı. (Upload-Post yapılandırması veya erişimi gerekli.)
      </div>
    );
  }
  const raw = summary.raw;
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-medium">
          Hesap özeti · @{String(raw.profile_username ?? "—")}
        </p>
        <p className="text-xs text-muted">
          {String(raw.start_date ?? "")} — {String(raw.end_date ?? "")}
        </p>
      </div>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <div className="rounded-lg border border-border bg-surface-2 px-3 py-2">
          <p className="text-[10px] uppercase tracking-wide text-muted">Toplam görüntüleme</p>
          <p className="text-lg font-semibold">{fmt(raw.views_total)}</p>
        </div>
        <div className="rounded-lg border border-border bg-surface-2 px-3 py-2">
          <p className="text-[10px] uppercase tracking-wide text-muted">Toplam gösterim</p>
          <p className="text-lg font-semibold">{fmt(raw.total_impressions)}</p>
        </div>
      </div>
      <p className="mt-2 text-[11px] text-muted">
        Kaynak: Upload-Post (salt-okuma). Değerler platformdan gerçek zamanlı gelir.
      </p>
    </div>
  );
}

function PostCard({ approval, analytics }: { approval: Approval; analytics: ApprovalAnalytics | null }) {
  const snapshot = analytics?.snapshots?.[0] ?? null;
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="flex items-start gap-3">
        {approval.subject_media_id ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={mediaContentUrl(approval.subject_media_id)}
            alt="İçerik"
            className="h-20 w-16 shrink-0 rounded-lg border border-border object-cover"
          />
        ) : null}
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate font-medium">
              {approval.subject_label ?? approval.subject_type}
            </span>
            <span className="text-xs text-muted">
              {approval.published_at
                ? new Date(approval.published_at).toLocaleString("tr-TR")
                : ""}
            </span>
          </div>
          {snapshot ? (
            <>
              {snapshot.post_url ? (
                <a
                  href={snapshot.post_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-accent hover:underline"
                >
                  Instagram&apos;da görüntüle → {snapshot.platform}
                </a>
              ) : null}
              <MetricGrid metrics={snapshot.metrics} />
              <p className="mt-2 text-[11px] text-muted">
                Kaynak: {snapshot.source ?? "—"} ·{" "}
                {snapshot.collected_at
                  ? new Date(snapshot.collected_at).toLocaleString("tr-TR")
                  : ""}
              </p>
            </>
          ) : (
            <p className="mt-3 text-sm text-muted">
              Henüz metrik yok. &quot;Metrikleri yenile&quot; ile çek.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

async function AnalyticsBody() {
  await connection();
  let approvals: Approval[] = [];
  try {
    approvals = await serverGet<Approval[]>("/api/v1/approvals?state=published");
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        İstatistikler yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  let summary: Summary | null = null;
  try {
    summary = await serverGet<Summary>("/api/v1/analytics/summary");
  } catch {
    summary = null;
  }

  const rows = await Promise.all(
    approvals.map(async (approval) => {
      try {
        const analytics = await serverGet<ApprovalAnalytics>(
          `/api/v1/analytics/approvals/${approval.id}`,
        );
        return { approval, analytics };
      } catch {
        return { approval, analytics: null };
      }
    }),
  );

  return (
    <div className="space-y-6">
      <SummaryCard summary={summary} />

      {approvals.length === 0 ? (
        <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
          Henüz yayınlanmış içerik yok. Onaylanan bir içeriği yayınlayınca metrikler burada görünür.
        </p>
      ) : (
        <section>
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted">
            Yayınlanan içerikler ({approvals.length})
          </h2>
          <div className="space-y-3">
            {rows.map(({ approval, analytics }) => (
              <PostCard key={approval.id} approval={approval} analytics={analytics} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

export default function AnalyticsPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/analytics" />
      <main className="flex-1 p-8">
        <header className="mb-6 flex items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold">İstatistik</h1>
            <p className="mt-1 text-sm text-muted">
              Yayınlanan içeriklerin gerçek performansı (salt-okuma). Veriler platformdan çekilir.
            </p>
          </div>
          <AnalyticsRefresh />
        </header>
        <Suspense fallback={<div className="h-40 animate-pulse rounded-xl bg-surface" />}>
          <AnalyticsBody />
        </Suspense>
      </main>
    </div>
  );
}
