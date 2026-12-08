# UI Microcopy Rollout Reference

Use this for a narrowly scoped text or label change in an existing Firebase-hosted web form.

## Workflow

1. Identify the authoritative source tree and confirm the target file matches the live response before editing.
2. Read the nearby HTML and JavaScript together. Check that the requested instruction agrees with `required`, `minlength`, client validation, and Firebase Auth constraints. If the wording conflicts, ask one focused clarification before publishing.
3. Create a restore point for the exact target file and save the current live response.
4. Make the smallest semantic HTML change. If a form label uses CSS grid/flex, keep the label text and hint in one wrapper so the hint stays beside the label rather than becoming a separate row.
5. Run a focused structural assertion: the new wording appears exactly once, the old wording is absent, and existing input/button IDs and constraints remain unchanged.
6. Deploy a preview channel first. Verify with `curl -sSL` (clean URLs may redirect `/path/index.html` to `/path/`); compare the followed response body and SHA-256 to the local source.
7. Only after preview verification, deploy the site-targeted production config. Re-read every touched live file, verify response headers, and confirm companion CSS/JS hashes are unchanged when they were not edited.

## Safety notes

- Never publish a fixed password or access code without explicitly confirming the security trade-off; a value shown in UI is public.
- Do not treat a successful Firebase deploy command as proof of success until the final live body is read back.
- A failed broad test suite may contain unrelated stale contract tests; report the exact scope and still retain focused evidence for the changed file.
