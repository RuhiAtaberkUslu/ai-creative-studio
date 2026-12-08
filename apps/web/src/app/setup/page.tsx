import { SetupWizard } from "@/components/setup-wizard";
import { PageHeader } from "@/components/ui";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function SetupPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/setup" />
      <main className="flex-1 p-8">
        <PageHeader
          title="Kurulum"
          subtitle="Birkaç soruyla işletmeni tanıt. Sistem markayı ve ses taslağını kendi hazırlar."
        />
        <SetupWizard />
      </main>
    </div>
  );
}
