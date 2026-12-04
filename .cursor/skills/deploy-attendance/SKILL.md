---
name: deploy-attendance
description: >-
  Deploy juku-attendance to the CPA demo and tuition-centre Lightsail servers.
  Use when the user says deploy, update.sh, Lightsail, 部署, 正式機, 測試機,
  Ubuntu-Aqua-Attendance, or asks to put main on 35.73.36.116 or 57.180.114.85.
---

# Deploy attendance

Pushing `main` only publishes images. The servers stay on the old image until `update.sh` runs. Do the deploy from this machine. Do not ask the user to SSH if the key below exists.

## Servers

| Machine | IP | Site | This repo |
| --- | --- | --- | --- |
| Ubuntu-Aqua-Attendance-Demo | 35.73.36.116 | CPA | Yes. Update this one first |
| Ubuntu-Aqua-Attendance | 57.180.114.85 | 補習社 | Yes. Back up, then update |
| Ubuntu-testing-deploy | not these IPs | Inventory | No. It pulls `aqua-erp-suite` |

Both attendance servers use a manual copy at `~/aqua-attendance/deploy`. `update.sh` pulls `ghcr.io/kendricklaii/aqua-attendance/{api,web}:main` and restarts containers. It does not update compose files. The API container runs `alembic upgrade head` on start.

## Before connecting

1. Confirm `.github/workflows/docker-publish.yml` for the commit to deploy finished green: `gh run list --workflow "docker-publish.yml" --limit 3`.
2. Read the live version: `curl.exe -sS --max-time 15 http://<ip>/api/health`. The `version` field looks like `main-<shortsha>`.
3. Use the key `C:\Users\Kendrick\.ssh\LightsailDefaultKey-ap-northeast-1.pem`. There is no SSH config. `SFORP.pem` does not log in to these hosts. On PowerShell, pass the remote script as a single-quoted here-string so `||` and `$()` are not parsed locally.

```powershell
ssh -i "$env:USERPROFILE\.ssh\LightsailDefaultKey-ap-northeast-1.pem" -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 ubuntu@<ip> @'
hostname
'@
```

## Update order

Demo first:

```bash
cd ~/aqua-attendance/deploy && sudo ./backup.sh && sudo ./update.sh
```

Wait until healthy, then confirm the version:

```bash
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  st=$(sudo docker inspect -f "{{.State.Health.Status}}" deploy-api-1 2>/dev/null || echo missing)
  echo "api=$st"
  if [ "$st" = healthy ]; then break; fi
  if [ "$st" = unhealthy ]; then sudo docker logs deploy-api-1 --tail 40; break; fi
  sleep 6
done
curl -sS --max-time 10 http://127.0.0.1/api/health
```

Repeat the same backup and update on `57.180.114.85` only after the demo API is healthy and its `version` matches the published commit. Tell the user to hard-refresh. Report both backup filenames.

If the API stays unhealthy, read `sudo docker logs deploy-api-1 --tail 80` and stop. Do not run `reset-db.sh`.

## Do not

- Deploy this repo to `Ubuntu-testing-deploy`.
- Put the PEM in git, CI, or the chat.
- Add a GitHub Actions job that SSHes to Lightsail unless the user explicitly asks to store the key as an Actions secret.
- Treat `backup.sh` on the server as the repo copy. `update.sh` does not refresh scripts. The server copy may still back up only the database.
