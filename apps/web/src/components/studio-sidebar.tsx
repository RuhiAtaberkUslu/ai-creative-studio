import Link from "next/link";

type Item = { name: string; href: string | null };
type Group = { label: string; items: Item[] };

const GROUPS: Group[] = [
  { label: "Kontrol", items: [{ name: "Asistan", href: "/chat" }, { name: "Panel", href: "/" }, { name: "Kurulum", href: "/setup" }, { name: "Kontrol Odası", href: "/agent" }] },
  {
    label: "İçerik",
    items: [
      { name: "İçerik Stüdyosu", href: "/content" },
      { name: "Takvim", href: "/calendar" },
      { name: "Onaylar", href: "/approvals" },
      { name: "İstatistik", href: "/analytics" },
    ],
  },
  { label: "Marka", items: [{ name: "Marka", href: "/brands" }] },
  { label: "Kitaplık", items: [{ name: "Medya", href: "/media" }] },
  {
    label: "Gelişmiş",
    items: [
      { name: "Projeler & Turlar", href: "/projects" },
      { name: "Tasarımlar", href: "/designs" },
      { name: "Videolar", href: "/videos" },
      { name: "Tasarım Stüdyosu", href: "/studio" },
      { name: "Yönetici", href: "/admin" },
    ],
  },
];

export function StudioSidebar({ active }: { active: string }) {
  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r border-border bg-surface md:flex">
      <div className="border-b border-border px-5 py-4">
        <p className="text-sm font-semibold tracking-wide">AI CREATIVE STUDIO</p>
        <p className="mt-0.5 text-xs text-muted">
          Private Tourism Creative Department
        </p>
      </div>

      <nav className="flex-1 space-y-4 overflow-y-auto p-3">
        {GROUPS.map((group) => (
          <div key={group.label}>
            <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-widest text-muted/70">
              {group.label}
            </p>
            <div className="space-y-1">
              {group.items.map((item) => {
                const base =
                  "flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors";
                if (!item.href) {
                  return (
                    <div
                      key={item.name}
                      className={`${base} cursor-default text-muted/50`}
                    >
                      <span>{item.name}</span>
                      <span className="text-[10px] uppercase tracking-wide">yakında</span>
                    </div>
                  );
                }
                const isActive = item.href === active;
                return (
                  <Link
                    key={item.name}
                    href={item.href}
                    className={`${base} ${
                      isActive
                        ? "bg-accent text-accent-fg"
                        : "text-muted hover:bg-surface-2 hover:text-foreground"
                    }`}
                  >
                    <span>{item.name}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-border px-5 py-3 text-xs text-muted">
        İçerik operasyonu — onaysız yayın yok
      </div>
    </aside>
  );
}
