import { notFound } from "next/navigation";
import { CraftWorkspace } from "@/components/craft-workspace";
import { craftAppUrl, getCraftApp } from "@/lib/craft";

export default async function WorkspacePage(props: PageProps<"/workspace/[app]">) {
  const { app } = await props.params;
  const searchParams = await props.searchParams;

  const meta = getCraftApp(app);
  if (!meta) notFound();

  const pick = (key: string) => {
    const value = searchParams[key];
    return typeof value === "string" ? value : undefined;
  };

  return (
    <CraftWorkspace
      appName={meta.name}
      src={craftAppUrl(app)}
      returnHref={pick("from") ?? "/media"}
      returnLabel={pick("fromLabel") ?? "Geri"}
      sourceAssetId={pick("asset")}
      sourceLabel={pick("name")}
    />
  );
}
