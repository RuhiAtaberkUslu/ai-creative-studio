import Link from "next/link";
import { Suspense } from "react";
import { connection } from "next/server";
import { ApprovalActions } from "@/components/approval-actions";
import { PreviewLink } from "@/components/preview-link";
import { StudioSidebar } from "@/components/studio-sidebar";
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

const STATE: Record<string, { label: string; className: string }> = {
  draft: { label: "Taslak", className: "text-muted" },
  in_review: { label: "Onayda", className: "text-warning" },
  changes_requested: { label: "Revizyon", className: "text-danger" },
  approved: { label: "Onaylandı", className: "text-success" },
  scheduled: { label: "Zamanlandı", className: "text-accent" },
  published: { label: "Yayınlandı", className: "text-success" },
  failed: { label: "Hata", className: "text-danger" },
};

const OPEN_STATES = new Set(["in_review", "changes_requested"]);
const ACTIONABLE = new Set(["in_review", "changes_requested", "approved", "scheduled", "failed"]);

function ApprovalCard({ approval }: { approval: Approval }) {
  const state = STATE[approval.state] ?? {
    label: approval.state,
    className: "text-muted",
  };
  const href =
    approval.subject_type === "design" ? `/designs/${approval.subject_id}` : null;

  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="flex items-start gap-3">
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
              className="h-20 w-16 rounded-lg border border-border object-cover"
            />
          </PreviewLink>
        ) : null}

        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between">
            <div className="min-w-0">
              {href ? (
                <Link href={href} className="truncate font-medium hover:underline">
                  {approval.subject_label ?? approval.subject_type}
                </Link>
              ) : (
                <span className="truncate font-medium">
                  {approval.subject_label ?? approval.subject_type}
                </span>
              )}
              <p className="text-xs text-muted">
                {approval.subject_type} ·{" "}
                {new Date(approval.created_at).toLocaleString("tr-TR")}
              </p>
            </div>
            <span className={`text-sm ${state.className}`}>{state.label}</span>
          </div>

          {ACTIONABLE.has(approval.state) ? (
            <div className="mt-3">
              <ApprovalActions approvalId={approval.id} state={approval.state} />
            </div>
          ) : null}

          {approval.state === "published" ? (
            <p className="mt-2 text-sm text-success">
              Yayınlandı ✓{approval.meta?.ig_media_id ? ` (IG: ${approval.meta.ig_media_id})` : ""}
            </p>
          ) : null}
          {approval.state === "failed" && approval.error ? (
            <p className="mt-2 text-sm text-danger">Yayın hatası: {approval.error}</p>
          ) : null}

          {approval.change_note ? (
            <p className="mt-2 text-sm text-danger">Değişiklik notu: {approval.change_note}</p>
          ) : approval.comment ? (
            <p className="mt-2 text-sm text-muted">Not: {approval.comment}</p>
          ) : null}
        </div>
      </div>
    </div>
  );
}

async function ApprovalList() {
  await connection();
  let approvals: Approval[] = [];
  try {
    approvals = await serverGet<Approval[]>("/api/v1/approvals");
  } catch {
    return (
      <p className="rounded-xl border border-border bg-surface p-5 text-sm text-danger">
        Onaylar yüklenemedi. API çalışıyor mu?
      </p>
    );
  }

  if (approvals.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-border bg-surface p-8 text-center text-sm text-muted">
        Henüz onay kaydı yok. Bir tasarım detayından &quot;Onaya gönder&quot;.
      </p>
    );
  }

  const pending = approvals.filter((a) => OPEN_STATES.has(a.state));
  const decided = approvals.filter((a) => !OPEN_STATES.has(a.state));

  return (
    <div className="space-y-6">
      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted">
          Bekleyen ({pending.length})
        </h2>
        {pending.length === 0 ? (
          <p className="text-sm text-muted">Bekleyen yok.</p>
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
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted">
            Sonuçlananlar
          </h2>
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
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Onaylar</h1>
          <p className="mt-1 text-sm text-muted">
            Onayla, ya da düz bir cümleyle değişiklik iste. Onaylanmadan hiçbir içerik yayımlanmaz.
          </p>
        </header>
        <Suspense
          fallback={<div className="h-40 animate-pulse rounded-xl bg-surface" />}
        >
          <ApprovalList />
        </Suspense>
      </main>
    </div>
  );
}
