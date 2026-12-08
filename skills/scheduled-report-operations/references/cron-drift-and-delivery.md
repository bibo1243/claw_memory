# Cron drift and delivery reference

## Model/provider drift

Hermes records creation-time snapshots for unpinned cron axes. If the current global model or provider differs from a saved snapshot, the scheduler can fail closed before making an inference call. The user-facing error includes wording like:

> Skipped to prevent unintended spend … global inference config drifted … job is unpinned.

This is a spend-safety behavior, not a failure of the report prompt. Pin the intended provider and model on the job, then run a manual verification.

## Evidence pattern

For a job such as `每小時進行報導`:

- `hermes cron list --all` confirms schedule, enabled state, last status, and next run.
- The cron output directory contains timestamped Markdown artifacts under `~/.hermes/cron/output/<job-id>/`.
- `hermes sessions list --source cron` identifies the corresponding cron session.
- Read the latest output/session and verify that the response is a substantive report. A scheduler result of `execution_success: true` alone is not enough.

## Internal-notification leakage

A parent cron agent may delegate work and produce its final answer, while delegated children finish later. Their asynchronous completion messages can be injected into the user's chat as `ASYNC DELEGATION BATCH COMPLETE`, exposing internal workflow rather than the requested report. For a self-contained recurring report, prohibit delegation and parallel fan-out in the prompt.

## Empty interval behavior

Hermes supports a `[SILENT]` sentinel for jobs that should suppress delivery when there is genuinely nothing new. If the user explicitly wants a report every tick, this sentinel must be forbidden in the job prompt. Require a normal status report that says there is no new data instead.

## Safe edit principle

Use the cron management command/tool to edit a job. Preserve the full original prompt; a prompt preview is truncated and must not be used to reconstruct the job. Append operational constraints rather than replacing the user's requested report scope.
