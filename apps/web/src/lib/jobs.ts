import { api } from "@/lib/client-api";

export type Job = {
  status: string;
  progress: number;
  stage: string | null;
  error: string | null;
};

/** Bir arka plan işi tamamlanana kadar yoklar. */
export async function waitForJob(
  jobId: string,
  onProgress?: (job: Job) => void,
): Promise<Job> {
  for (let i = 0; i < 300; i += 1) {
    const job = await api.get<Job>(`/api/v1/jobs/${jobId}`);
    onProgress?.(job);
    if (job.status === "succeeded") return job;
    if (job.status === "failed") throw new Error(job.error || "İş başarısız oldu.");
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  throw new Error("İş zaman aşımına uğradı.");
}
