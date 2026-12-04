export type CraftApp = {
  id: string;
  name: string;
  purpose: string;
  status: "ready" | "pending";
};

export const CRAFT_APPS: CraftApp[] = [
  {
    id: "vectorcraft",
    name: "Studio Vector",
    purpose: "Vektör illüstrasyon, poster ve şablon düzenleme (SVG/PDF)",
    status: "pending",
  },
  {
    id: "photocraft",
    name: "Studio Photo",
    purpose: "Katmanlı görsel düzenleme, rötuş, PSD",
    status: "pending",
  },
];

export function craftWebBase(): string {
  return process.env.NEXT_PUBLIC_CRAFT_WEB_URL ?? "http://localhost:8081";
}

export function craftAppUrl(id: string): string {
  return `${craftWebBase()}/${id}/`;
}

export function getCraftApp(id: string): CraftApp | undefined {
  return CRAFT_APPS.find((app) => app.id === id);
}
