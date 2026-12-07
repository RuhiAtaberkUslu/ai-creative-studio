import { SetupWizard } from "@/components/setup-wizard";
import { StudioSidebar } from "@/components/studio-sidebar";

export default function SetupPage() {
  return (
    <div className="flex min-h-screen">
      <StudioSidebar active="/setup" />
      <main className="flex-1 p-8">
        <header className="mb-6">
          <h1 className="text-2xl font-semibold">Kurulum</h1>
          <p className="mt-1 text-sm text-muted">
            Birkaç soruyla işletmeni tanıt. Sistem markayı ve ses taslağını kendi hazırlar.
          </p>
        </header>
        <SetupWizard />
      </main>
    </div>
  );
}
