# TrialBridge — Backup and Disaster Recovery

---

## Recovery objectives

| Objective | Target | Basis |
|-----------|--------|-------|
| Recovery Point Objective (RPO) | ≤ 24 hours | Daily automated backups |
| Recovery Time Objective (RTO) | ≤ 2 hours | Manual restore from most-recent backup |

These are targets, not guarantees. The actual values depend on backup health,
network bandwidth, and operator availability at the time of an incident.

> **Important:** Backup procedures are only as reliable as their last
> successfully tested restore. Run restore tests in a staging environment
> before relying on these procedures in production.

---

## What is backed up

| Data | Location | Method | Schedule |
|------|----------|--------|---------|
| Relational data (trials, patients, auth, sync state) | PostgreSQL | `pg_dump` | Daily at 03:30 UTC |
| ChromaDB vector index | Docker volume `chroma_data` | Volume snapshot or re-index | On-demand |
| Application configuration | `.env` file on server | Manual secure copy | On change |

### ChromaDB strategy

ChromaDB is a **derived, rebuildable index**. The authoritative source of truth
is PostgreSQL. If the vector index is lost, it can be fully regenerated:

```bash
# Regenerate the entire vector index from PostgreSQL data.
docker compose exec api python scripts/reindex_semantic.py
```

This eliminates the need to back up the ChromaDB volume separately, though a
volume-level backup (e.g. via Docker volume backup or cloud snapshot) can
reduce regeneration time for large datasets.

---

## PostgreSQL backup schedule

Backups are created by `scripts/backup_postgres.sh`. Run it via cron:

```cron
# Daily PostgreSQL backup at 03:30 UTC.
30 3 * * * /opt/trialbridge/scripts/backup_postgres.sh >> /var/log/trialbridge-backup.log 2>&1
```

Install the cron job on the deployment server:

```bash
crontab -e
# Add the line above, then save.
```

### Environment variables for the backup script

```bash
export POSTGRES_HOST=localhost          # or the Docker service hostname
export POSTGRES_PORT=5432
export POSTGRES_DB=trialbridge
export POSTGRES_USER=trialbridge
export PGPASSWORD=<your-postgres-password>  # never hard-code
export BACKUP_DIR=/backups/postgres
export BACKUP_RETENTION_DAYS=30         # keep 30 days of backups
export BACKUP_ENCRYPT=true              # recommended for production
export BACKUP_GPG_KEY_ID=<gpg-key-id>  # required when BACKUP_ENCRYPT=true
```

### Backup file naming

Backups are named `{database}_{timestamp}.dump.gz[.gpg]`, for example:
```
trialbridge_20261223T033000Z.dump.gz.gpg
```

### Backup storage

Store backups on a **different physical host or cloud bucket** from the
production server. Options:

- AWS S3 / compatible object storage (use `aws s3 cp` after each backup)
- Hetzner Storage Box via rsync/SFTP
- A secondary server via rsync

Example S3 upload (append to `backup_postgres.sh` or as a separate step):
```bash
aws s3 cp "${BACKUP_PATH}" "s3://your-bucket/trialbridge/backups/" \
    --storage-class STANDARD_IA \
    --sse aws:kms
```

### Retention policy

| Copy | Retention |
|------|-----------|
| Local (`BACKUP_DIR`) | 30 days (configurable via `BACKUP_RETENTION_DAYS`) |
| Remote (S3 / object store) | 90 days (configure via bucket lifecycle rules) |

---

## Recovery procedures

### Scenario 1: Accidental data deletion or corruption

1. Stop the API container to prevent further writes:
   ```bash
   docker compose stop api
   ```
2. Identify the last clean backup:
   ```bash
   ls -lt /backups/postgres/ | head -20
   ```
3. Run the restore script:
   ```bash
   export PGPASSWORD=<password>
   ./scripts/restore_postgres.sh /backups/postgres/trialbridge_<timestamp>.dump.gz
   ```
4. Verify migration state:
   ```bash
   docker compose exec api alembic current
   # Should show the latest revision.
   ```
5. Restart the API:
   ```bash
   docker compose start api
   ```
6. Verify health:
   ```bash
   curl https://your-domain/health/ready
   ```

### Scenario 2: Complete server failure (restore to new host)

1. Provision a new server and install Docker + Compose.
2. Clone the repository:
   ```bash
   git clone https://github.com/Pranavgaikwad007/TRIALBRIDGE.git /opt/trialbridge
   ```
3. Restore the `.env` file from your secure backup copy.
4. Start PostgreSQL only:
   ```bash
   docker compose -f infrastructure/docker-compose.yml up -d postgres
   ```
5. Copy the backup file to the new server:
   ```bash
   scp /backups/postgres/trialbridge_<timestamp>.dump.gz new-server:/tmp/
   ```
   Or download from remote storage.
6. Run the restore script.
7. Start remaining services:
   ```bash
   docker compose -f infrastructure/docker-compose.yml \
                  -f infrastructure/docker-compose.prod.yml \
                  up -d
   ```
8. Regenerate the ChromaDB index if the volume was not migrated:
   ```bash
   docker compose exec api python scripts/reindex_semantic.py
   ```

### Scenario 3: ChromaDB index loss only

No data loss — only regenerate the index:
```bash
docker compose exec api python scripts/reindex_semantic.py
```

---

## Backup verification

Run a restore test at least once per quarter in a staging environment:

1. Copy a production backup file to the staging server.
2. Run `restore_postgres.sh` targeting the staging database.
3. Start the API against the restored database.
4. Verify `GET /health/ready` returns 200.
5. Run a sample trial search and confirm results are present.
6. Document the test date and outcome.

**Do not claim backups are working until at least one restore test has
been completed successfully.**

---

## Security controls for backups

- Backup files are `chmod 600` and stored in a `chmod 700` directory.
- Production backups are GPG-encrypted before writing to disk.
- The GPG private key is stored separately from the backup storage.
- Off-site storage uses server-side encryption (SSE).
- Access to the backup bucket is restricted to the backup operator role (least privilege).
