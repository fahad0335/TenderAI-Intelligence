# Release and deployment checklist

Use a fresh copy for each release. Record outcomes for the specific target.

## Before publication

- [ ] Confirm repository name, owner, branch, visibility, description and publication approval.
- [ ] Review status, staged diff, tracked files, binary samples and history for secrets and personal data.
- [ ] Verify only fictional or authorized material is included. Check every documentation link and diagram.
- [ ] Test a fresh clone with `uv sync --locked`, `uv pip check` and Module 10.
- [ ] Run the full suite, recorded metric check, real model exercise and regular localhost launcher.
- [ ] Review dependency licensing and choose a project license separately.

## Before hosting

- [ ] Obtain explicit deployment approval and define who can access the instance.
- [ ] Verify CPU wheels, cold-start time, memory and disk under concurrent load.
- [ ] Build and run the container as a non-root user. Inspect the build context. Check health and a real session.
- [ ] Keep the shared upload sample and agent API disabled. Configure private secrets, TLS, rate limits and budgets.
- [ ] Test two fictional accounts for isolation, expiry, company switching and history access.
- [ ] Verify the storage volume survives a restart. Test encrypted backup and restore against a disposable path.
- [ ] Review document retention, logs, external processing consent and incident response.
- [ ] Exercise missing-key, missing-model, unreadable-page and unavailable-storage scenarios.

## Rollback

- [ ] Preserve the last approved image and a consistent pre-migration backup.
- [ ] Pause writes and isolate the failed instance. Check schema compatibility before switching releases.
- [ ] Restore into a separate location if necessary. Verify login, report access and sample retrieval before reopening access.
