# 生產部署

生產伺服器腳本與 compose 檔案。

詳細部署指南請見 [docs/PROJECT-HANDBOOK.md](../docs/PROJECT-HANDBOOK.md) §3。

## 前置需求

- Ubuntu 22.04+（或任何有 Docker 的 Linux）
- 已登入 GitHub Container Registry（GHCR）以拉取私有 image
- DNS A 記錄將 `APP_DOMAIN` 與 `API_DOMAIN` 指向伺服器 IP

## 首次設定

```bash
cd deploy/
cp .env.example .env
# 編輯 .env — 設定 SECRET_KEY、QR_SECRET、POSTGRES_PASSWORD、域名、image tag
./first-boot.sh
```

## 更新（新版本 image）

```bash
cd deploy/
./update.sh
```

`.env` 嘅 `WEB_IMAGE` / `API_IMAGE` 用 `:main` 時，update.sh 永遠拉最新 build。
行緊邊版可喺 web footer 或 `GET /api/health`（`version` 欄位）睇到。

### Rollback（改返舊版）

每個 build 除咗 `:main` / `:vX.Y.Z`，仲有一個 `sha-<commit>` tag。
將 `.env` 嘅 image tag 改做想返去嘅版本，再 `./update.sh`：

```bash
# .env
WEB_IMAGE=ghcr.io/<org>/juku-attendance/web:sha-a1b2c3d
API_IMAGE=ghcr.io/<org>/juku-attendance/api:sha-a1b2c3d
```

## 備份

### 手動備份

```bash
cd deploy/
./backup.sh
```

備份檔寫入 `./backups/`，自動保留最近 14 份。

### 排程備份（建議）

加入伺服器 crontab，每天 03:00 自動備份：

```bash
0 3 * * * cd /path/to/deploy && ./backup.sh >> ./backups/backup.log 2>&1
```

## 還原

```bash
cd deploy/
./restore.sh backups/attendance_20250604_030000.sql.gz
```

**警告**：還原會先 DROP 既有資料庫，再從備份重建。還原期間 API container 會被停止。

## Feature flags

### `INVENTORY_ENABLED`（Inventory 模組）

- `docker-compose.prod.yml` 嘅 `api.environment` 有 `INVENTORY_ENABLED: ${INVENTORY_ENABLED:-false}`；預設關。
- 開嘅方法：`.env` 設 `INVENTORY_ENABLED=true` + compose 檔有嗰行 env。**注意**：測試機和正式機的 `deploy/` 部署方式唔同——測試機（`Ubuntu-testing-deploy`）係 git clone（`~/juku-attendance`），用 `git pull` 更新 compose；CPA、CCTH、補習社係手工複製（`~/aqua-attendance/deploy`），`update.sh` 只 pull images，唔會更新 compose——舊版 compose 要手加 `INVENTORY_ENABLED: ${INVENTORY_ENABLED:-false}` 呢行先 work。
- 現況（2026-12-03）：`Ubuntu-testing-deploy` 已改拉 `aqua-erp-suite` image。CPA、CCTH 同補習社拉本 repo `:main`，`INVENTORY_ENABLED` 預設 `false`。
- 關嗰陣：`/api/inventory/*` 全部 404；web 側欄冇 Inventory 群組。
- 驗證：`curl -s http://localhost/api/features` → `{"inventory":true|false,"job_management":true|false,"office_scan_billing":true|false}`（或者瀏覽器開 `<site>/api/features`）。

### `JOB_MANAGEMENT_ENABLED`（Job Management，CPA 工時）

- 在 CPA（`35.73.36.116`）和 CCTH（`18.177.165.166`）開。補習社不設，品牌 `aqua` 亦會隱藏側欄。
- 開的方法：`.env` 設 `JOB_MANAGEMENT_ENABLED=true`，並在伺服器的 `docker-compose.prod.yml` 的 `api.environment` 手動加 `JOB_MANAGEMENT_ENABLED: ${JOB_MANAGEMENT_ENABLED:-false}`（手工複製的 compose 不會自動更新）。細節見手冊 §1.16。

### `OFFICE_SCAN_BILLING_ENABLED`（出勤與帳單頁）

- 預設開。CCTH 設 `false`，側欄隱藏 QR Codes、Attendance Log、Summaries、Payroll、Services、Invoices、Credit Notes、Receipts。
- 關的方法：`.env` 設 `OFFICE_SCAN_BILLING_ENABLED=false`，並在伺服器的 `docker-compose.prod.yml` 的 `api.environment` 手動加 `OFFICE_SCAN_BILLING_ENABLED: ${OFFICE_SCAN_BILLING_ENABLED:-true}`。

## 檔案說明

| 檔案 | 用途 |
|------|------|
| `docker-compose.prod.yml` | 生產服務（Caddy、web、API、PostgreSQL、Redis） |
| `Caddyfile` | 反向代理 + HTTPS（自動 TLS） |
| `.env` | 密鑰與設定（不在 git 中） |
| `first-boot.sh` | 安裝 Docker、拉取 image、啟動服務 |
| `update.sh` | 拉取最新 image 並重啟 container |
| `backup.sh` | `pg_dump` + gzip + 輪替 |
| `restore.sh` | 從 `.sql.gz` 備份還原 |
