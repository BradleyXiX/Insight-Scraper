import test from "node:test";
import assert from "node:assert/strict";
import { summarizeBatch } from "./batch.ts";

test("summarizeBatch counts empty, succeeded, failed, cancelled, queued, and running jobs", () => {
  const summary = summarizeBatch([
    { status: "queued", result_count: 0 },
    { status: "running", result_count: 0 },
    { status: "succeeded", result_count: 12 },
    { status: "succeeded", result_count: 7 },
    { status: "empty", result_count: 0 },
    { status: "empty", result_count: 0 },
    { status: "failed", result_count: 0 },
    { status: "cancelled", result_count: 0 },
  ]);

  assert.deepEqual(summary, {
    queued: 1,
    running: 1,
    done: 2,
    empty: 2,
    failed: 2,
    totalLeads: 19,
    hasActive: true,
  });
});

test("summarizeBatch marks hasActive false when all jobs are terminal", () => {
  const summary = summarizeBatch([
    { status: "empty", result_count: 0 },
    { status: "succeeded", result_count: 5 },
    { status: "failed", result_count: 0 },
  ]);

  assert.equal(summary.hasActive, false);
  assert.equal(summary.totalLeads, 5);
  assert.equal(summary.empty, 1);
  assert.equal(summary.done, 1);
  assert.equal(summary.failed, 1);
});
