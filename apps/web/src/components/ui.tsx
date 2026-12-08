"use client";

import type { ReactNode } from "react";

/**
 * Paylaşılan UI kit — tüm sayfaların tek görsel doğruluk kaynağı.
 * Operate yüzeyi: sessiz hiyerarşi, tek gölge sistemi, tutarlı rozet/düğme.
 */

// --- düzen ---

export function PageHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  return (
    <header className="mb-8 flex items-end justify-between gap-4">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        {subtitle ? <p className="mt-1 text-sm text-muted">{subtitle}</p> : null}
      </div>
      {action}
    </header>
  );
}

export function Card({
  children,
  className = "",
  padded = true,
}: {
  children: ReactNode;
  className?: string;
  padded?: boolean;
}) {
  return (
    <section
      className={`rounded-2xl border border-border bg-surface ${padded ? "p-5" : ""} ${className}`}
    >
      {children}
    </section>
  );
}

export function CardTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-4 flex items-baseline justify-between gap-3">
      <h2 className="text-sm font-semibold text-foreground/90">{children}</h2>
      {aside}
    </div>
  );
}

// --- durum rozetleri (renkli metin yerine boyalı hap) ---

const TONES: Record<string, string> = {
  neutral: "bg-surface-2 text-muted border-border",
  accent: "bg-accent/12 text-accent border-accent/25",
  success: "bg-success/12 text-success border-success/25",
  warning: "bg-warning/12 text-warning border-warning/25",
  danger: "bg-danger/12 text-danger border-danger/25",
};

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: keyof typeof TONES | string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium leading-4 ${
        TONES[tone] ?? TONES.neutral
      }`}
    >
      {children}
    </span>
  );
}

/** Tanımlı durum→ton/etiket eşlemeleri (yüzey bazında genişletilebilir). */
export function statusTone(status: string): string {
  const map: Record<string, string> = {
    in_review: "warning",
    changes_requested: "warning",
    pending: "warning",
    approved: "success",
    scheduled: "accent",
    published: "success",
    sent: "success",
    resolved: "success",
    failed: "danger",
    rejected: "danger",
    needs_human: "warning",
    planning: "warning",
    planned: "accent",
    running: "warning",
    waiting_approval: "accent",
    done: "neutral",
    draft: "neutral",
    new: "accent",
    ignored: "neutral",
    queued: "neutral",
    succeeded: "success",
    active: "success",
  };
  return map[status] ?? "neutral";
}

// --- düğmeler (tek varyant seti) ---

const BTN = {
  primary:
    "rounded-lg bg-accent px-3.5 py-2 text-sm font-medium text-accent-fg transition-opacity hover:opacity-90 disabled:opacity-40",
  success:
    "rounded-lg bg-success px-3.5 py-2 text-sm font-medium text-black transition-opacity hover:opacity-90 disabled:opacity-40",
  outline:
    "rounded-lg border border-border px-3.5 py-2 text-sm text-foreground/90 transition-colors hover:border-accent/50 disabled:opacity-40",
  ghost:
    "rounded-lg px-3 py-2 text-sm text-muted transition-colors hover:text-foreground disabled:opacity-40",
  danger:
    "rounded-lg border border-danger/40 px-3.5 py-2 text-sm text-danger transition-colors hover:bg-danger/10 disabled:opacity-40",
};

export function Button({
  children,
  variant = "outline",
  ...rest
}: {
  children: ReactNode;
  variant?: keyof typeof BTN;
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type="button" {...rest} className={`${BTN[variant]} ${rest.className ?? ""}`}>
      {children}
    </button>
  );
}

// --- boş durum ---

export function EmptyState({
  icon,
  title,
  body,
  action,
}: {
  icon?: ReactNode;
  title: string;
  body?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-border px-6 py-12 text-center">
      {icon ? <div className="mb-3 text-accent">{icon}</div> : null}
      <p className="text-sm font-medium">{title}</p>
      {body ? <p className="mt-1 max-w-sm text-sm text-muted">{body}</p> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

// --- istatistik (hero-metric kalıbı YOK: satır içi değer vurgusu) ---

export function Stat({
  label,
  value,
  hint,
  tone,
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: string;
}) {
  return (
    <div className="rounded-xl border border-border bg-surface px-4 py-3">
      <p className="text-xs text-muted">{label}</p>
      <p
        className={`mt-1 text-xl font-semibold tabular-nums ${
          tone === "success"
            ? "text-success"
            : tone === "warning"
              ? "text-warning"
              : tone === "danger"
                ? "text-danger"
                : ""
        }`}
      >
        {value}
      </p>
      {hint ? <p className="mt-0.5 text-[11px] text-muted">{hint}</p> : null}
    </div>
  );
}

// --- iskelet ---

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-xl bg-surface ${className}`} />;
}

// --- satır (liste öğeleri için tek kalıp) ---

export function Row({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`flex items-center gap-3 rounded-xl border border-border bg-surface-2 px-3.5 py-2.5 text-sm ${className}`}
    >
      {children}
    </div>
  );
}
