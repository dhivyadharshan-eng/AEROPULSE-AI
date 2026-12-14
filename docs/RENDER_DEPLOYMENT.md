# AEROPULSE AI — Render deployment (Phase 9F)

## Recommended deployment

This repository includes a Render Blueprint (`render.yaml`) for a single-instance
Streamlit web service. It configures the Streamlit health endpoint, bounded OpenAQ
request settings, Python 3.11.11, and a persistent disk mounted at `/var/data`.
SQLite is stored at `/var/data/aeropulse.sqlite3` so measurements survive normal
service restarts and redeployments.

The Blueprint uses Render's Starter web-service plan and a 1 GB persistent disk.
Persistent disks are a paid Render feature; confirm current plan and disk pricing in
your Render dashboard before applying the Blueprint.

## Deploy from GitHub

1. Push the Phase 9F files to the existing GitHub repository.
2. In Render, create or update the service from the repository's `render.yaml`
   (Blueprint). If keeping an existing service, manually apply the equivalent settings
   below instead of creating a second service.
3. Confirm the start command is:

   ```bash
   streamlit run app.py --server.address 0.0.0.0 --server.port $PORT --server.headless true
   ```

4. Confirm the health check path is `/_stcore/health`.
5. Confirm the persistent disk is mounted at `/var/data` and the environment variable
   `AEROPULSE_DB` is `/var/data/aeropulse.sqlite3`.
6. Add `OPENAQ_API_KEY` and `AEROPULSE_DIAGNOSTICS_TOKEN` as secret environment
   variables in Render. Use a long, unique diagnostics token. Do not commit either
   value to GitHub or place secrets in `render.yaml`.
7. Deploy and inspect the build and runtime logs for missing packages, failed startup,
   permission errors, or database path errors.

## Existing Render service caution

Do not create a second service or attach a new empty disk without first deciding what
to do with the existing SQLite database. A new persistent disk starts empty. If the
current service already stores valuable observations in an ephemeral filesystem,
back up/export that database before changing `AEROPULSE_DB`; otherwise old records
will not automatically appear on the new disk.

If the service already has a persistent disk, retain its existing mount path and
set `AEROPULSE_DB` to the database file on that disk. Never point SQLite at a
read-only application directory.

## SQLite scaling constraint

This deployment is intentionally a single web-service instance. SQLite on a
persistent disk is suitable for this single-instance setup; do not scale the service
to multiple instances sharing the same SQLite file. For multi-instance scaling, move
to a server database such as PostgreSQL in a separately planned migration. This phase
does not change the database schema or perform such a migration.

## Post-deploy verification checklist

- [ ] Render reports the service as Live and the health check passes.
- [ ] The app loads all five primary sidebar sections.
- [ ] The six AI Intelligence sections open without errors.
- [ ] Live Air Quality displays existing stored observations.
- [ ] A manual OpenAQ collection succeeds, or reports a clear partial/failure status.
- [ ] OpenAQ records remain after a controlled redeploy/restart.
- [ ] Database Diagnostics reports a healthy SQLite database.
- [ ] Diagnostics rejects an incorrect token and never displays secret values.
- [ ] Logs do not contain API keys, diagnostics tokens, or full credential-bearing URLs.

A successful build or health check alone does not prove persistence, API connectivity,
or the complete UI. Perform the checklist against the live service.
