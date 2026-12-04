import { connection } from "next/server";
import { serverGet } from "@/lib/api";

type ProviderStatus = {
  name: string;
  configured: boolean;
  reachable: boolean;
  detail: string;
};

type ProvidersStatus = { text: ProviderStatus; image: ProviderStatus };

const LABELS: Record<string, string> = {
  text: "Metin (brief/slogan)",
  image: "Görsel üretimi",
};

function badge(provider: ProviderStatus) {
  if (provider.configured && provider.reachable)
    return { text: "hazır", className: "text-success" };
  if (provider.reachable) return { text: "eksik yapılandırma", className: "text-warning" };
  return { text: "kapalı", className: "text-muted" };
}

export async function ProviderStatusCard() {
  await connection();

  let status: ProvidersStatus | null = null;
  try {
    status = await serverGet<ProvidersStatus>("/api/v1/providers/status");
  } catch {
    return null;
  }
  if (!status) return null;

  const rows: [string, ProviderStatus][] = [
    ["text", status.text],
    ["image", status.image],
  ];

  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <h2 className="mb-4 text-sm font-semibold uppercase tracking-wide text-muted">
        AI Sağlayıcıları
      </h2>
      <ul className="space-y-2">
        {rows.map(([key, provider]) => {
          const b = badge(provider);
          return (
            <li
              key={key}
              className="rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm"
            >
              <div className="flex items-center justify-between">
                <span>{LABELS[key] ?? key}</span>
                <span className={`text-xs ${b.className}`}>{b.text}</span>
              </div>
              <p className="mt-1 text-xs text-muted">
                {provider.name} · {provider.detail || "—"}
              </p>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
