# Runbook

One Ubuntu server running `docker-compose.prod.yml`. Not deployed yet, so treat the first run as a test.

## First deploy

1. Create a server with at least 2 GB of RAM. Open ports 80 and 443 to everyone, and 22 only to where you deploy from. GitHub's runners have no fixed address, so automatic deploys need 22 open to all, with key login only.
2. Point your domain at it.
3. Copy `deploy/setup_ec2.sh` over and run `sudo bash setup_ec2.sh`.
4. Create `/opt/studypilot/.env` from `.env.example`. Set `SITE_ADDRESS` and `PUBLIC_HOST` to the domain, and use new secrets. Run `chmod 600 .env`.
5. In the GitHub repository, add the secrets `EC2_HOST`, `EC2_SSH_KEY` and `EC2_KNOWN_HOSTS` (the output of `ssh-keyscan <host>`, checked against the server).
6. Set the repository variable `DEPLOY_ENABLED` to `true`. The next push to main deploys once CI passes.

## Everyday tasks

Run these in `/opt/studypilot`. `release.sh` records the running images in `current_release`, and compose needs them:

```bash
read -r API_IMAGE WEB_IMAGE < current_release; export API_IMAGE WEB_IMAGE
alias dc='docker compose -f docker-compose.prod.yml'
```

| Task | Command |
|---|---|
| Status | `dc ps` |
| Logs | `dc logs --tail 100 api` |
| One request's logs | `dc logs api \| grep <x-request-id header>` |
| Back up now | `bash deploy/backup.sh` |
| Go back a version | `bash deploy/release.sh <old api image> <old web image>` |

## Restore a backup

This replaces the current data.

```bash
dc stop api
dc exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < backups/<file>.dump
dc start api
```

## When something breaks

| Symptom | Likely cause |
|---|---|
| Health returns 503 | The database is down. Check `dc ps` and `dc logs db` |
| Answers fail with 502 | Gemini is unavailable, or the key or quota is wrong. The API log has the reason |
| Documents fail with "The server restarted" | Expected after a deploy. Upload them again |
| MCP returns 421 | `PUBLIC_HOST` doesn't match the address in use |
| No HTTPS certificate | The domain doesn't point here yet, or port 80 is closed |
