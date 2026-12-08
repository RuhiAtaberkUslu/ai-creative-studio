import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { ApprovalActions } from "@/components/approval-actions";
import { PreviewLink } from "@/components/preview-link";
import { StudioSidebar } from "@/components/studio-sidebar";
import { Badge, Card, EmptyState, PageHeader, Skeleton, statusTone } from "@/components/ui";
import { mediaContentUrl, serverGet } from "@/lib/api";

type Approval = {
  id: string;
  subject_type: string;
  subject_id: string;
  status: string;
  state: string;
  subject_label: string | null;
  subject_media_id: string | null;
  comment: string | null;
  change_note: string | null;
  published_at: string | null;
  error: string | null;
  meta: { ig_media_id?: string } | null;
  created_at: string;
  decided_at: string | null;
};

const STATE_LABEL: Record<string, string> = {
  draft: "Taslak",
  in_review: "Onayda",
  changes_requested: "Revizyon",
  approved: "Onaylandı",
  scheduled: "Zamanlandı",
  published: "Yayınlandı",
  failed: "Hata",
};

const OPEN_STATES = new Set(["in_review", "changes_requested"]);
const ACTIONABLE = new Set(["in_review", "changes_requested", "approved", "scheduled", "failed"]);

function timeAgo(value: string | null): string {
  if (!value) return "";
  try {
    const diff = Date.now() - new Date(value).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 60) return `${mins} dk önce`;
    const hours = Math.floor(mins / 60);
    if (hours < 24) return `${hours} sa önce`;
    const days = Math.floor(hours / 24);
    return `${days} gün önce`;
  } catch {
    return "";
  }
}

function ApprovalCard({ approval }: { approval: Approval }) {
  const href =
    approval.subject_type === "design" ? `/designs/${approval.subject_id}` : null;
  const isPublished = approval.state === "published";

  return (
    <Card className={isPublished ? "opacity-80" : ""}>
      <div className="flex items-start gap-4">
        {approval.subject_media_id ? (
          <PreviewLink
            designId={approval.subject_type === "design" ? approval.subject_id : undefined}
            videoId={approval.subject_type === "video" ? approval.subject_id : undefined}
            approvalId={approval.id}
            approvalState={approval.state}
            className="shrink-0"
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={mediaContentUrl(approval.subject_media_id)}
              alt="İçerik"
              className="h-24 w-[4.5rem] rounded-xl border border-border object-cover"
            />
          </PreviewLink>
        ) : null}

        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              {href ? (
                <Link href={href} className="truncate text-sm font-medium hover:underline">
                  {approval.subject_label ?? approval.subject_type}
                </Link>
              ) : (
                <span className="truncate text-sm font-medium">
                  {approval.subject_label ?? approval.subject_type}
                </span>
              )}
              <p className="mt-0.5 text-xs text-muted">
                {approval.subject_type === "design" ? "Tasarım" : "Video"} ·{" "}
                {timeAgo(approval.created_at)}
              </p>
            </div>
            <Badge tone={statusTone(approval.state)}>
              {STATE_LABEL[approval.state] ?? approval.state}
            </Badge>
          </div>

          {isPublished ? (
            <p className="mt-3 text-xs text-success">
              Yayınlandı · {timeAgo(approval.published_at)}
            </p>
          ) : null}
          {approval.state === "failed" && approval.error ? (
            <p className="mt-3 text-xs text-danger">Hata: {approval.error}</p>
          ) : null}
          {approval.change_note ? (
            <p className="mt-3 rounded-lg bg-danger/8 px-3 py-1.5 text-xs text-danger">
              Not: {approval.change_note}
            </p>
          ) : approval.comment ? (
            <p className="mt-3 text-xs text-muted">Not: {approval.comment}</p>
          ) : null}

          {ACTIONABLE.has(approval.state) && !isPublished ? (
            <div className="mt-4 border-t border-border pt-4">
              <ApprovalActions approvalId={approval.id} state={approval.state} />
            </div>
          ) : null}
        </div>
      </div>
    </Card>
  );
}

async function ApprovalList() {
  await connection();
  let approvals: Approval[] = [];
  try {
    approvals = await serverGet<Approval[]>("/api/v1/approvals");
  } catch {
    return (
      <Card className="text-sm text-danger">
        Onaylar yüklenemedi. API çalışıyor mu?
      </Card>
    );
  }

  if (approvals.length === 0) {
    return (
      <EmptyState
        title="Henüz onay kaydı yok"
        body="Bir tasarım detayından “Onaya gönder” dediğinde burada listelenir; onaylanmadan hiçbir şey yayımlanmaz."
      />
    );
  }

  const pending = approvals.filter((a) => OPEN_STATES.has(a.state));
  const decided = approvals.filter((a) => !OPEN_STATES.has(a.state));

  return (
    <div className="space-y-8">
      <section>
        <h2 className="mb-3 text-sm font-semibold">
          Karar bekleyen{" "}
          {pending.length > 0 ? (
            <span className="ml-1 rounded-full bg-warning/15 px-2 py-0.5 text-[11px] font-medium text-warning">
              {pending.length}
            </span>
          ) : null}
        </h2>
        {pending.length === 0 ? (
          <p className="text-sm text-muted">Bekleyen yok — her şey yolunda.</p>
        ) : (
          <div className="space-y-3">
            {pending.map((a) => (
              <ApprovalCard key={a.id} approval={a} />
            ))}
          </div>
        )}
      </section>

      {decided.length > 0 ? (
        <section>
          <h2 className="mb-3 text-sm font-semibold text-muted">Sonuçlananlar</h2>
          <div className="space-y-3">
            {decided.map((a) => (
              <ApprovalCard key={a.id} approval={a} />
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}

export default function ApprovalsPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/approvals" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Onaylar"
          subtitle="Onayla ya da düz bir cümleyle değişiklik iste. Onaylanmadan hiçbir içerik yayımlanmaz."
        />
        <Suspense fallback={<Skeleton className="h-40" />}>
          <ApprovalList />
        </Suspense>
      </main>
    </div>
  );
}
