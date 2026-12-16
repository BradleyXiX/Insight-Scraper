import type { ScrapeJob } from "./jobs.ts";

export interface BatchSummary {
  queued: number;
  running: number;
  done: number;
  empty: number;
  failed: number;
  totalLeads: number;
  hasActive: boolean;
}

export function summarizeBatch(
  jobs: Pick<ScrapeJob, "status" | "result_count">[],
): BatchSummary {
  let queued = 0;
  let running = 0;
  let done = 0;
  let empty = 0;
  let failed = 0;
  let totalLeads = 0;

  for (const job of jobs) {
    totalLeads += job.result_count || 0;
    switch (job.status) {
      case "queued":
        queued += 1;
        break;
      case "running":
        running += 1;
        break;
      case "succeeded":
        done += 1;
        break;
      case "empty":
        empty += 1;
        break;
      case "failed":
      case "cancelled":
        failed += 1;
        break;
    }
  }

  return {
    queued,
    running,
    done,
    empty,
    failed,
    totalLeads,
    hasActive: queued > 0 || running > 0,
  };
}
