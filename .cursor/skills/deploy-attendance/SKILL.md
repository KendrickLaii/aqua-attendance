---
name: deploy-attendance
description: >-
  Deploy juku-attendance to the CPA, CCTH EC2, and tuition-centre
  Lightsail servers. Use when the user says deploy, update.sh, Lightsail,
  EC2, 部署, 正式機, 測試機, Ubuntu-Aqua-Attendance, CCTH, or asks to put
  main on 35.73.36.116, 18.177.165.166, or 57.180.114.85.
---

# Deploy attendance

Pushing `main` only publishes images. The servers stay on the old image until `update.sh` runs. Do the deploy from this machine. Do not ask the user to SSH if the key for that host exists.

## Servers

| Machine | IP | Site | Key | This repo |
| --- | --- | --- | --- | --- |
| Ubuntu-Aqua-Attendance-Demo | 35.73.36.116 | CPA | `C:\Users\Kendrick\.ssh\LightsailDefaultKey-ap-northeast-1.pem` | Yes. Update this one first |
| ccth-erp | 18.177.165.166 | CCTH | `C:\Users\Kendrick\Desktop\gold-key\ccth-erp-key.pem` | Yes. Update after CPA is healthy |
| Ubuntu-Aqua-Attendance | 57.180.114.85 | 補習社 | `C:\Users\Kendrick\.ssh\LightsailDefaultKey-ap-northeast-1.pem` | Yes. Back up, then update last |
| Ubuntu-testing-deploy | not these IPs | Inventory | — | No. It pulls `aqua-erp-suite` |

All three attendance servers use a manual copy at `~/aqua-attendance/deploy`. `update.sh` pulls `ghcr.io/kendricklaii/aqua-attendance/{api,web}:main` and restarts containers. It does not update compose files. The API container runs `alembic upgrade head` on start.

CCTH is CPA brand (`APP_BRAND=cpa`) with Job Management on. It is a separate database from CPA. Lightsail `ubuntu` needs `sudo` for Docker. CCTH `ubuntu` is already in the `docker` group.

## Before connecting

1. Confirm `.github/workflows/docker-publish.yml` for the commit to deploy finished green: `gh run list --workflow "docker-publish.yml" --limit 3`.
2. Read the live version: `curl.exe -sS --max-time 15 http://<ip>/api/health`. The `version` field looks like `main-<shortsha>`.
3. Use the key for that host from the table above. There is no SSH config. `SFORP.pem` does not log in to these hosts. On PowerShell, pass the remote script as a single-quoted here-string so `||` and `$()` are not parsed locally.

Lightsail:

```powershell
ssh -i "$env:USERPROFILE\.ssh\LightsailDefaultKey-ap-northeast-1.pem" -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 ubuntu@<ip> @'
hostname
'@
```

CCTH:

```powershell
ssh -i "C:\Users\Kendrick\Desktop\gold-key\ccth-erp-key.pem" -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 ubuntu@18.177.165.166 @'
hostname
'@
```

## Update order

CPA first:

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

Then CCTH `18.177.165.166`, same backup and update, without `sudo`:

```bash
cd ~/aqua-attendance/deploy && ./backup.sh && ./update.sh
```

On CCTH, drop `sudo` from the health-check commands too.

Update 補習社 `57.180.114.85` only after CPA and CCTH are healthy and their `version` matches the published commit. Tell the user to hard-refresh. Report all backup filenames.

After all three servers are healthy, move the deployed notes in `USER-UPDATES.md` from `# 未部署` to `# 已部署` under the deploy date. Compare against `git show <deployed sha>:USER-UPDATES.md` and leave newer notes pending. Apply any `>` notes about replacing older lines, then remove those notes. If nothing is pending, write `目前沒有待部署的更新。` Include this with the `CHANGELOG.md` deploy record commit.

If the API stays unhealthy, read `docker logs deploy-api-1 --tail 80` and stop. Do not run `reset-db.sh`.

## Do not

- Deploy this repo to `Ubuntu-testing-deploy`.
- Put the PEM in git, CI, or the chat.
- Add a GitHub Actions job that SSHes to the servers unless the user explicitly asks to store the key as an Actions secret.
- Treat `backup.sh` on the server as the repo copy. `update.sh` does not refresh scripts. The server copy may still back up only the database.
- Point the CPA mobile APK at CCTH unless the user asks. The current CPA APK still uses `35.73.36.116`.
