import { connection } from "next/server";
import { getServerApiBaseUrl } from "@/lib/api";

type ComponentStatus = { status: string; detail?: string };

type HealthResponse = {
  status: "ok" | "degraded";
  version: string;
  components: Record<string, ComponentStatus>;
};

const COMPONENT_LABELS: Record<string, string> = {
  database: "PostgreSQL",
  redis: "Redis",
};

async function fetchHealth(): Promise<HealthResponse | null> {
  const base = getServerApiBaseUrl();
  try {
    const res = await fetch(`${base}/api/v1/health`);
    if (!res.ok) return null;
    return (await res.json()) as HealthResponse;
  } catch {
    return null;
  }
}

function StatusDot({ ok }: { ok: boolean }) {
  return (
    <span
      className={`inline-block h-2.5 w-2.5 rounded-full ${
        ok ? "bg-success" : "bg-danger"
      }`}
      aria-hidden
    />
  );
}

export async function HealthPanel() {
  // Request zamanında çalışmasını garanti et (cacheComponents ile uyumlu).
  await connection();
  const health = await fetchHealth();

  if (!health) {
    return (
      <div className="rounded-xl border border-border bg-surface p-5">
        <div className="flex items-center gap-2">
          <StatusDot ok={false} />
          <h3 className="text-sm font-medium">API bağlantısı kurulamadı</h3>
        </div>
        <p className="mt-2 text-sm text-muted">
          API servisine ulaşılamıyor. <code className="font-mono">docker compose ps</code>{" "}
          ile servislerin durumunu kontrol edin.
        </p>
      </div>
    );
  }

  const entries = Object.entries(health.components);

  return (
    <div className="rounded-xl border border-border bg-surface p-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <StatusDot ok={health.status === "ok"} />
          <h3 className="text-sm font-medium">
            Sistem Durumu:{" "}
            <span className={health.status === "ok" ? "text-success" : "text-warning"}>
              {health.status === "ok" ? "Sağlıklı" : "Kısmi"}
            </span>
          </h3>
        </div>
        <span className="font-mono text-xs text-muted">v{health.version}</span>
      </div>

      <ul className="mt-4 space-y-2">
        {entries.map(([key, value]) => {
          const ok = value.status === "ok";
          return (
            <li
              key={key}
              className="flex items-center justify-between rounded-lg border border-border bg-surface-2 px-3 py-2 text-sm"
            >
              <span className="flex items-center gap-2">
                <StatusDot ok={ok} />
                {COMPONENT_LABELS[key] ?? key}
              </span>
              <span className={ok ? "text-success" : "text-danger"}>
                {ok ? "bağlı" : (value.detail ?? "hata")}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
