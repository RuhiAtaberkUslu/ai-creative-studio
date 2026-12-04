import Link from "next/link";

type ModuleEntry = {
  name: string;
  href: string | null;
};

const MODULES: ModuleEntry[] = [
  { name: "Dashboard", href: "/" },
  { name: "Brand Intelligence", href: "/brands" },
  { name: "Projeler & Turlar", href: "/projects" },
  { name: "Tasarım Stüdyosu", href: "/studio" },
  { name: "Tasarımlar", href: "/designs" },
  { name: "Campaign Creator", href: null },
  { name: "AI Design Studio", href: null },
  { name: "AI Motion Studio", href: null },
  { name: "Video Editor", href: null },
  { name: "Catalog Builder", href: null },
  { name: "Template Engine", href: null },
  { name: "Quality Control", href: null },
];

export function StudioSidebar({ active }: { active: string }) {
  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-border bg-surface">
      <div className="border-b border-border px-5 py-4">
        <p className="text-sm font-semibold tracking-wide">AI CREATIVE STUDIO</p>
        <p className="mt-0.5 text-xs text-muted">
          Private Tourism Creative Department
        </p>
      </div>
      <nav className="flex-1 space-y-1 p-3">
        {MODULES.map((module) => {
          const isActive = module.href === active;
          const base =
            "flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors";
          if (!module.href) {
            return (
              <div key={module.name} className={`${base} text-muted/60 cursor-default`}>
                <span>{module.name}</span>
                <span className="text-[10px] uppercase tracking-wide">yakında</span>
              </div>
            );
          }
          return (
            <Link
              key={module.name}
              href={module.href}
              className={`${base} ${
                isActive
                  ? "bg-accent text-accent-fg"
                  : "text-muted hover:bg-surface-2 hover:text-foreground"
              }`}
            >
              <span>{module.name}</span>
            </Link>
          );
        })}
      </nav>
      <div className="border-t border-border px-5 py-3 text-xs text-muted">
        PHASE 1 — Foundation
      </div>
    </aside>
  );
}
