# AQUA 專案手冊（統合版）

> 本手冊為 juku-attendance 嘅統合文件：系統架構、本地開發、生產部署、CI/CD、運維、已知缺口、Mobile 發布、資料庫設計。最後更新：2026-10-27。版本歷史見 [CHANGELOG.md](../CHANGELOG.md)。

---

## 目錄

1. [專案概述](#1-專案概述)
   - [1.2 全專案檔案對照](#12-全專案檔案對照)
   - [1.9 課程資料模型](#19-課程資料模型)
   - [1.10 學費發票](#110-學費發票)
   - [1.11 學費收條](#111-學費收條)
   - [1.12 員工更表](#112-員工更表)
   - [1.13 出勤彙總與薪資](#113-出勤彙總與薪資)
   - [1.14 Inventory 模組](#114-inventory-模組2026-10-27-推翻原決定)
   - [1.15 品牌](#115-品牌per-server-brand)
   - [1.16 Job Management](#116-job-managementcpa-工時)
2. [本地開發與快速開始](#2-本地開發與快速開始)
3. [生產部署](#3-生產部署)
4. [CI/CD 說明](#4-cicd-說明)
5. [已知缺口](#5-已知缺口)
6. [運維手冊](#6-運維手冊)
7. [Mobile 開發與發布](#7-mobile-開發與發布)
8. [發布記錄](#8-發布記錄)
9. [附錄](#9-附錄)
10. [資料庫](#10-資料庫)
    - [10.1 設計決策](#101-設計決策)
    - [10.2 核心 ER 圖](#102-核心-er-圖)
    - [10.3 Inventory ER 圖](#103-inventory-er-圖042054)

設計原則與下次加功能的提醒見 [DESIGN-GUIDE.md](DESIGN-GUIDE.md)。

---

## 1. 專案概述

### 1.1 系統架構

AQUA Attendance 是一款**多據點 QR 簽到／簽退**系統：教職員與學生（或學員）以 **Unit** 身份存在（非登入帳號），透過簽名 QR 碼進出；**管理員**（`admin` / `superadmin`）透過 Web 與 Mobile App 管理據點、人員、掃描與薪資彙總。

產品品牌與介面為通用「AQUA Attendance／AQUA 出席」。資料模型仍偏教育／培訓場景（學生學校、班級、監護人等欄位；種子資料亦有補習班風格示範），但**不限單一補習班**——已支援多據點（`locations`）、據點白名單掃描與員工薪資。多組織（multi-tenant）尚未實作。


```text
┌─────────────────────────────────────────────────────────────┐
│  Units（staff / student）+ Locations（多據點）                 │
│  每人有一個簽名 QR（JWT）— 掃描時需指定 location_id              │
└───────────────────────────────┬─────────────────────────────┘
                                │ scan
                                ▼
┌─────────────┐     ┌──────────────┐     ┌─────────────────────────┐
│  Mobile App │────▶│   FastAPI    │◀────│   Vue 3 Web App         │
│  (Expo/RN)  │     │  apps/api    │     │  apps/web/attendance/   │
│  QR scanner │     │              │     │  admin console          │
└─────────────┘     └──────┬───────┘     └─────────────────────────┘
                           │
                    ┌──────┴───────┐
                    │  PostgreSQL  │
                    │  (+ Redis)   │
                    └──────────────┘
```

| 概念 | 說明 |
| ------ | ------ |
| **User** (`users`) | 登入帳號：`user`、`admin` 或 `superadmin`。`admin` 和 `user` 要在 `user_locations` 指派 Team，未指派看不到資料。`admin` 是該 Team 的負責人：可以建立和修改自己 Team 的 `user` 帳號，也可以刪自己 Team 的薪資紀錄。刪帳號、刪 Team、Audit Logs 只限 `superadmin`。`is_active` 只控制辦公室登入；關掉後，已連結的員工仍可用 PIN 登入員工頁 |
| **Unit** (`units`) | 可簽到的實體。目前可建立／出勤：`staff`、`student`。`device`、`goods` 為 schema／未來擴充，API 與 UI **尚未開放建立**；出勤端點有 `unit_type` 白名單 |
| **Location** (`locations`) | 據點／分校；掃描必須帶 `location_id`，且 Unit 須在該據點的允許名單內 |
| **Profile** (`student_profiles` / `staff_profiles`) | 類型專屬資料：學生（學校、監護人）／員工（雇用類型、薪資） |
| **Attendance event** | `check_in`、`check_out`、`manual_correction` 或 `auto_checkout` |
| **Attendance summary** | 預計算的日／月彙總（`attendance_summaries`）；瀏覽讀 DB，重算用 Generate — 見 §1.13 |
| **Payroll record** | 薪資計算結果快照（`payroll_records`） |
| **Audit log** | 資料異動稽核記錄（`audit_logs`） |
| **Course SPU** | 課程科目（`course_spus`）。課程家族的「概念層」，例如「小學數學」 |
| **Course SKU** | 可報名的具體開班／場次（`course_skus`），隸屬於一個 SPU；含 `price`、`billing_unit`（`monthly` 月費／`yearly` 年費／`per_session`；Aqua 顯示堂費，CPA 顯示 One-off (一次性)）、`meeting_weekdays` |
| **Course enrollment** | 學生 unit 與 SKU 的報名記錄（`course_enrollments`）；同一學生同一 SKU 目前僅能一筆（含起迄日） |
| **Tuition invoice** | 學生某月學費單（`tuition_invoices` + `tuition_invoice_lines`）。**不是** Vuexy `/apps/invoice` 模板 |

### 1.2 倉庫結構

| 路徑 | 說明 |
| ------ | ------ |
| `apps/api/` | FastAPI — 認證、Unit、Location、Profile、QR 簽名、Attendance、薪資、稽核、課程資料、學費發票 |
| `apps/web/` | Vue 3 管理後台 (`src/pages/attendance/`)，基於 AQUA 模板 |
| `apps/mobile/` | Expo App — QR 掃描器 + 歷史紀錄 |
| `docker-compose.yml` | 開發：PostgreSQL + Redis + API |
| `deploy/` | 生產：Caddy + web + api + db |
| `docs/` | 本手冊（`PROJECT-HANDBOOK.md`）＋ `archive/`（舊工作記錄） |

#### 1.2 全專案檔案對照

改產品檔時，先讀這一節對應的表，直接開列出的檔。不要先全庫搜路徑。新增、搬移或改名時，同一份文件改動要更新這一列。

不列入：Vuexy 模板頁（`apps/web/src/pages/{apps,front-pages,pages,dashboards}`）、`plugins/fake-api`、`node_modules`、產生檔（`*.d.ts`）、快取。那些不是產品畫面。

路徑前綴：頁面 `apps/web/src/pages/attendance/`（員工更表除外）、元件 `apps/web/src/components/attendance/`、Web API `apps/web/src/api/attendance/`、router `apps/api/app/routers/`、API 測試 `apps/api/tests/`。Web 測試在 `apps/web/src/utils/`。畫面表內只寫檔名。

| 畫面 | 網址 | 頁面 | 主要元件 | Web API | Router／測試 |
| ------ | ------ | ------ | ------ | ------ | ------ |
| Dashboard | `/attendance/dashboard` | `dashboard.vue` | 頁面本身；CCTH 用 `OfficeOverviewDashboard.vue` | `events.ts`、`units.ts`、`locations.ts`、`autoCheckout.ts`、`timesheets.ts`、`shifts.ts` | `attendance.py`、`auto_checkout.py`；`test_scan.py`、`test_auto_checkout.py` |
| Unit Management | `/attendance/units` | `units.vue` | `units/UnitListPage.vue`、`UnitFormDialog.vue`、`UnitQrDialogs.vue` | `units.ts` | `units.py`；`test_units.py`；Web `unitFormPayload.test.ts` |
| Student Management | `/attendance/clients` | `clients.vue` | 同上，`fixed-type="student"`；另有 `units/ClientImportDialog.vue` | `units.ts`、`clientImport.ts` | `units.py`；`test_units.py`、`test_client_import.py`、`test_list_filters.py` |
| Staff Management | `/attendance/staff` | `staff.vue` | 同上，`fixed-type="staff"`；另有 `jobManagement/StaffPicker.vue` | `units.ts`、`timesheets.ts` | `units.py`、`staff_profiles.py`、`timesheets.py`；`test_units.py`、`test_timesheet_workflow.py`、`test_list_filters.py` |
| Policy Guide | `/attendance/job-management/guide` | `job-management/guide.vue` | `jobManagement/GuideShot.vue` | 無 | 無 |
| Reference Lists | `/attendance/job-management/lists` | `job-management/lists.vue` | 頁面本身 | `jobLists.ts`、`timesheets.ts` | `job_lists.py`、`timesheets.py`；`test_job_lists.py` |
| Engagement Master | `/attendance/job-management/jobs` | `job-management/jobs.vue` | `jobManagement/JobFormDialog.vue`、`StaffPicker.vue` | `jobs.ts`、`units.ts`、`timesheets.ts` | `jobs.py`；`test_jobs.py`、`test_staff_job_links.py`、`test_list_filters.py` |
| Daily Timesheet | `/attendance/job-management/my-timesheet` | `job-management/my-timesheet.vue` | `jobManagement/TimesheetEntryDialog.vue`、`TimesheetHistoryDialog.vue` | `timesheets.ts`、`jobs.ts`、`jobLists.ts` | `timesheets.py`；`test_timesheets.py` |
| Approvals | `/attendance/job-management/review` | `job-management/review.vue` | `jobManagement/TimesheetReviewBoard.vue`、`TimesheetHistoryDialog.vue` | 在元件內，`timesheets.ts`；篩選選項 `composables/useJobFilterOptions.ts`（其他工時報表及 Staff Management 共用） | `timesheets.py`；`test_timesheet_review.py`、`test_timesheet_workflow.py` |
| HR Review | `/attendance/job-management/hr-review` | `job-management/hr-review.vue` | `jobManagement/TimesheetHistoryDialog.vue` | `timesheets.ts` | `timesheets.py`；`test_timesheet_workflow.py` |
| All Timesheets | `/attendance/job-management/all-lines` | `job-management/all-lines.vue` | `jobManagement/DateRangePresets.vue`、`TimesheetHistoryDialog.vue` | `timesheets.ts` | `timesheets.py`；`test_timesheet_review.py`、`test_timesheet_workflow.py`、`test_list_filters.py` |
| Summary Dashboard | `/attendance/job-management/dashboard` | `job-management/dashboard.vue` | `jobManagement/DateRangePresets.vue`。列印在 `utils/printTimesheetDashboard.ts` | `timesheets.ts`、`jobs.ts` | `timesheets.py`；`test_timesheet_dashboard.py`；Web `printTimesheetDashboard.test.ts` |
| QR Codes | `/attendance/qr-codes` | `qr-codes.vue` | `UnitQrDialogs.vue` | `units.ts` | `qr.py`；`test_scan.py` |
| Attendance Log | `/attendance/log` | `log.vue` | 頁面本身 | `events.ts`、`units.ts` | `attendance.py`；`test_scan.py` |
| Summaries | `/attendance/summaries` | `summaries.vue` | `summaries/SummariesOverviewTab.vue`、`SummariesDetailView.vue` | `summaries.ts` | `attendance_summaries.py`；`test_summary_day_refresh.py` |
| Shifts | `/attendance/shifts` | `shifts.vue` | `shifts/ShiftDialog.vue`、`ShiftTemplatesDialog.vue`、`ShiftTemplatePicker.vue`、`ShiftTimeField.vue`、`ShiftWeekGrid.vue`、`ShiftPrintDialog.vue` | `shifts.ts` | `shifts.py`；`test_shifts.py`；Web `shiftDisplay.test.ts`、`printShiftWeek.test.ts` |
| Staff shift login | `/staff/shifts`，工時頁 `?view=guide\|timesheet\|dashboard` | `apps/web/src/pages/staff/shifts.vue` | `shifts/ShiftWeekGrid.vue`、`ShiftTimeField.vue`、`ShiftTemplatePicker.vue`；內嵌 `job-management/guide.vue`、`my-timesheet.vue`、`dashboard.vue`。PIN session 判斷在 `utils/attendanceSession.ts` | `staffShifts.ts` | `staff_shifts.py`、`timesheets.py`（`app/deps.py` 的 `TimesheetActor`）；`test_staff_shifts.py`、`test_timesheet_workflow.py` |
| Payroll | `/attendance/payroll` | `payroll.vue` | `payroll/PayrollGenerateTab.vue`、`PayrollReviewTab.vue`、`PayrollHistoryTab.vue`、`PayrollDetailCard.vue`、`PayrollPayDialog.vue` | `payroll.ts`、`summaries.ts` | `payroll_records.py`；`test_payroll_status.py`、`test_payroll_payment.py`、`test_payroll_stats.py`；Web `payrollDisplay.test.ts` |
| Courses | `/attendance/courses` | `courses.vue` | `courses/CourseCatalogPanels.vue`、`CourseRosterSection.vue`、`CourseSkuDialog.vue`、`CourseSpuDialog.vue` | `courses.ts` | `course_spus.py`、`course_skus.py`、`course_enrollments.py`；`test_courses.py` |
| Inventory | `/attendance/inventory/*` | `inventory/*.vue`，側欄一項對一個檔。Start Here 是 `workflow.vue`，Stock Overview 是 `index.vue` | `inventory/` | `inventory.ts`、`inventoryPurchasing.ts`、`inventorySales.ts`、`inventoryInvoicing.ts`、`inventoryReports.ts` | `inventory.py`、`inventory_purchasing.py`、`inventory_sales.py`、`inventory_invoicing.py`、`inventory_reports.py`；`test_inventory*.py` |
| Invoices | `/attendance/invoices` | `invoices.vue` | `invoices/InvoiceListPage.vue`（`variant="invoice"`）、`InvoiceManualDialog.vue`、`InvoiceBillsSection.vue`、`InvoicePrintVersionDialog.vue`、`StatCards.vue`。列印在 `utils/printTuitionInvoice.ts`、`printTuitionDebitNote.ts`。E.CPA logo 在 `apps/web/public/brands/ecpa-logo.png` | `tuitionInvoices.ts`、`units.ts` | `tuition_invoices.py`、`invoice_jobs.py`；`test_tuition_invoices.py`、`test_invoice_jobs.py`；Web `invoiceDisplay.test.ts`、`printTuitionDebitNote.test.ts` |
| Credit Notes | `/attendance/credit-notes` | `credit-notes.vue` | 同上，`variant="credit"`。列印在 `utils/printTuitionCreditNote.ts` | 同上 | 同上；Web `printTuitionCreditNote.test.ts` |
| Receipts | `/attendance/receipts` | `receipts/index.vue`、`receipts/new.vue` | `StatCards.vue` | `tuitionReceipts.ts`、`tuitionInvoices.ts` | `tuition_receipts.py`；`test_tuition_receipts.py` |
| Notifications | `/attendance/notifications` | `notifications.vue` | 頁面本身 | `notifications.ts` | `notifications.py` |
| Audit Logs | `/attendance/audit-logs` | `audit-logs.vue` | 頁面本身 | `auditLogs.ts` | `audit_logs.py`；`test_audit_coverage.py`、`test_list_filters.py` |
| Location Management | `/attendance/locations` | `locations.vue` | `locations/LocationCard.vue`、`LocationBasicTab.vue`、`LocationHoursEditor.vue`、`LocationPhotosTab.vue`、`LocationContactTab.vue`、`LocationExtraTab.vue`、`LocationAttachmentsTab.vue` | `locations.ts`、`locationAttachments.ts` | `locations.py`、`location_attachments.py`；`test_locations.py`、`test_location_attachments.py`；Web `locationHours.test.ts` |
| User Management | `/attendance/users` | `users.vue` | `ChangePasswordDialog.vue` | `users.ts`、`auth.ts` | `users.py`、`auth.py`；`test_auth.py`、`test_timesheet_workflow.py`、`test_list_filters.py` |
| Login | `/attendance/login` | `login.vue` | 頁面本身 | `stores/useAttendanceAuthStore.ts` | `auth.py`；`test_auth.py`、`test_login_rate_limit.py` |

##### API

前綴 `apps/api/`。Schema 與同名 model／router 放在 `app/schemas/`。

| 用途 | 檔案 |
| ------ | ------ |
| 應用入口、掛 router、`/api/features` | `app/main.py` |
| 設定與環境變數 | `app/config.py`、`.env.example` |
| 資料庫連線 | `app/database.py` |
| 登入與權限依賴 | `app/deps.py`、`app/auth_cookies.py`、`app/services/auth.py`、`app/services/team_access.py` |
| 限流 | `app/limiter.py` |
| 香港時間 | `app/attendance_tz.py` |
| Migration | `alembic.ini`、`alembic/versions/`。目前 head **072** |
| 種子 | `seed.py`；Job 示範 `seed_job_demo.py`；Inventory `seed_inventory.py`；發票／收條 `seed_invoices.py`、`seed_receipts.py` |
| 測試設定 | `pytest.ini`、`tests/conftest.py` |
| 出勤寫入與掃描 | `app/routers/attendance.py`、`app/services/attendance.py`、`app/services/attendance_scan.py`、`app/models/attendance.py` |
| 自動簽退 | `app/routers/auto_checkout.py`、`app/services/auto_checkout.py` |
| 彙總 | `app/routers/attendance_summaries.py`、`app/services/summary_generator.py`、`app/services/overtime.py` |
| 薪資 | `app/routers/payroll_records.py`、`app/services/payroll_generator.py`、`app/services/payroll_status.py` |
| Unit／Client／Staff | `app/routers/units.py`、`app/services/unit.py`、`app/services/client_import.py`、`app/models/unit.py`、`app/models/student_profile.py`、`app/models/staff_profile.py` |
| Location | `app/routers/locations.py`、`app/routers/location_attachments.py`、`app/services/attachments.py`、`app/services/media_storage.py` |
| 課程 | `app/routers/course_spus.py`、`course_skus.py`、`course_enrollments.py`、`app/services/course_enrollment_expiry.py` |
| 學費發票／收條 | `app/routers/tuition_invoices.py`、`tuition_receipts.py`、`invoice_jobs.py`、`app/services/tuition_invoice_generator.py` |
| 更表 | `app/routers/shifts.py`、`staff_shifts.py`、`app/services/staff_shifts.py` |
| Job Management | `app/routers/jobs.py`、`job_lists.py`、`timesheets.py`、`app/services/job_lists.py`、`app/services/timesheets.py`、`app/services/timesheet_export.py`、`app/models/timesheet_entry.py` |
| Inventory | `app/routers/inventory.py`、`inventory_purchasing.py`、`inventory_sales.py`、`inventory_invoicing.py`、`inventory_reports.py`、`app/services/inventory.py`、`app/services/inventory_alerts.py` |
| QR | `app/routers/qr.py`、`app/services/qr.py` |
| 帳號／稽核／通知／上傳 | `app/routers/users.py`、`auth.py`、`audit_logs.py`、`notifications.py`、`uploads.py`、`app/services/audit_log.py` |

##### Web 共用

前綴 `apps/web/src/`。各畫面自己的頁面和 API client 見上面畫面表。

| 用途 | 檔案 |
| ------ | ------ |
| 側欄 | `navigation/vertical/custom-pages.ts`、`navigation/vertical/index.ts` |
| 路由與登入守衛 | `plugins/1.router/index.ts`、`plugins/1.router/guards.ts` |
| 登入狀態 | `stores/useAttendanceAuthStore.ts` |
| HTTP | `utils/api.ts`、`utils/attendanceApi.ts`、`utils/authApi.ts`、`api/attendance/auth.ts` |
| 品牌與功能開關 | `config/brands.ts`、`composables/useBranding.ts`、`composables/useFeatureFlags.ts`、`apps/web/index.html`、`apps/web/public/favicon.ico`、`apps/web/public/brands/cpa-logo.png`、`apps/web/public/brands/yingda-logo.png` |
| 頁面權限 | `composables/useAttendanceAdminGate.ts`、`utils/attendanceCasl.ts`、`plugins/casl/ability.ts` |
| 錯誤訊息 | `utils/formatApiDetail.ts` |
| 工時顯示 | `utils/timesheetDisplay.ts` |
| 產品文案 | 跟畫面走，例如 `utils/shiftStaffCopy.ts`、`utils/billingStaffCopy.ts`。沒有獨立 i18n 目錄 |

##### Mobile

前綴 `apps/mobile/`。

| 用途 | 檔案 |
| ------ | ------ |
| 入口與導航 | `App.tsx`、`app/index.tsx`、`src/navigation/AppNavigator.tsx` |
| 登入 | `src/screens/LoginScreen.tsx`、`src/services/auth.ts`、`src/services/storage.ts` |
| 掃碼 | `src/screens/ScannerScreen.tsx`、`src/services/attendance.ts`、`src/utils/qrToken.ts`、`src/utils/scanErrors.ts` |
| QR 顯示 | `src/screens/QRDisplayScreen.tsx` |
| 歷史 | `src/screens/HistoryScreen.tsx`、`src/utils/historyListView.ts` |
| 地點 | `src/services/locations.ts`、`src/utils/locationName.ts` |
| HTTP | `src/services/api.ts` |
| 文案 | `src/i18n/` |

##### 部署與文件

| 用途 | 檔案 |
| ------ | ------ |
| 本機資料庫 | `docker-compose.yml` |
| 正式機 | `deploy/docker-compose.prod.yml`、`deploy/.env.example`、`deploy/Caddyfile`、`deploy/update.sh`、`deploy/backup.sh`、`deploy/restore.sh`、`deploy/first-boot.sh`、`deploy/reset-db.sh` |
| Image | `apps/api/Dockerfile`、`apps/web/prod.Dockerfile` |
| CI | `.github/workflows/ci.yml`、`.github/workflows/docker-publish.yml` |
| 部署步驟 | `.cursor/skills/deploy-attendance/SKILL.md` |
| 規則與手冊 | `AGENTS.md`、`docs/PROJECT-HANDBOOK.md`、`docs/DESIGN-GUIDE.md`、`CHANGELOG.md`、`USER-UPDATES.md` |

### 1.3 QR Token 流程

1. 管理員呼叫 `GET /api/qr/token/{unit_id}` → 取得簽名 JWT
2. Payload：`{ sub: unit_id, ver: qr_token_version, jti, iat, type: "qr" }`
3. 以 `QR_SECRET` 簽名（與 `SECRET_KEY` 分離）
4. **無到期日** — 同一個 QR 印在識別證/鎖定畫面；掃描時記錄簽到或簽退
5. 掃描器將 token 與 **`location_id`** POST 到 `/api/attendance/scan`（可選先呼叫 `/api/attendance/scan/preview`）
6. 伺服器驗證簽名、`ver`，以及該 Unit 是否允許在此據點掃描；版本過期 → "rotated"

**輪替**：`POST /api/qr/token/{unit_id}/refresh` 會增加 `qr_token_version`，使舊 QR 失效。

QR Codes 頁（`/attendance/qr-codes`）可按註冊地點篩選，並分頁顯示。`GET /api/units?registered_location_id=` 只返回該 `registered_location_id` 的單位；不傳則全部。`scan_location_id` 返回 Scan locations 包含該 Team 的單位，呼叫者必須有這個 Team，否則 **403**。有 `scan_location_id` 時不再用登記 Team 限制名單，所以登記在別的 Team、但可在這個 Team 掃描的 Client 或 Staff 也會出現。

### 1.4 簽到/簽退切換邏輯

- 請求可帶明確的 `event_type`（`check_in` / `check_out`）；未帶時依 `attendance_status` 自動切換：`checked_out` → `check_in`；`checked_in` → `check_out`
- 若最後一次 event 在**前一日（Asia/Hong_Kong）**，下一次掃描一律從 `check_in` 開始（處理跨夜）
- 管理員可透過 `POST /api/attendance/manual` 手動校正；亦可 `POST /api/attendance/{id}/void` 作廢事件
- 儀表板「currently on site」橫額只講有幾多人和叫人開名單。名單每人兩行：第一行姓名同註冊 Team（`registered_location`），第二行打卡時間同最後打卡地點（`last_event_location`）。最後事件係香港今日只顯示時間，否則顯示日期加時間。長文字換行。關閉當日的說明放在名單下面。

### 1.5 防重複掃描（Debounce）

同一個 Unit 在 `SCAN_DEBOUNCE_SECONDS`（預設 3 秒）內被重複掃描，會回傳**同一筆**既有 event（適用於櫃檯雙擊），不會產生重複 row。

### 1.6 API 授權

| Endpoint | 所需權限 |
| ---------- | ---------- |
| `POST /api/auth/register` | 無（一律 **403** — 使用 User Management） |
| `POST /api/auth/login`, `/refresh` | 無。`users.is_active` 為 false 時登入回 **403** Account disabled，refresh 和後續辦公室請求也拒絕。HttpOnly `attendance_refresh` 只在真正的 HTTPS（或 `X-Forwarded-Proto: https`）先加 Secure。HTTP 正式機不會因為 30 分鐘 access token 過期而登出 |
| `GET /api/auth/me` | Bearer |
| `POST /api/auth/change-password` | Bearer。改自己的密碼，要對現在的密碼。現在密碼不對回 400，畫面留在改密碼視窗，不會登出。任何登入角色都可以，不能改別人。新密碼 6–128 字、UTF-8 最多 72 bytes（bcrypt 上限），超過回 422；建立／修改帳號密碼同一規則 |
| `GET/POST/PATCH /api/users` | `admin` 只可建立和修改自己 Team 的 `user` 帳號（不能改成 `admin`／`superadmin`，不能指派自己沒有的 Team，其他 Team 的指派會保留；不能設定 `is_hr_reviewer`／`hr_can_review_own`，也不能修改 HR reviewer 帳號，**403**）；`superadmin` 管理全部帳號。列表可按 `role`、`is_hr_reviewer`、`is_active`、`location_id` 篩選；`search` 包括 username、全名和 email。`is_active` 只控制辦公室登入；關掉後員工 PIN、更表和員工頁工時仍可用 |
| `DELETE /api/users/:id` | **Superadmin** |
| `GET/POST/PATCH/DELETE /api/units` | Admin。列表可按 `audit_grade_id`、`entity_category`、`staff_status`（`missing_employee_id`／`pin_not_set`／`no_login`／`office_login_off`）篩選；`search` 包括 Employee ID |
| `POST /api/units/client-import/preview`、`POST /api/units/client-import` | 辦公室帳號；只限 `APP_BRAND=cpa`（否則 **404**）。上傳 DRJ 客戶名單 `.xlsx`（標題列要有 Customer ID、Customer Name、Contact、Telephone 1、Bill To Address 1、Bill To Address 2）。新客戶登記 Team 固定為名稱或 code 是 `DRJ` 的地點，掃描地點是 `DRJA` 和 `DRJ`；對不到、多過一個、或未啟用回 **422**。呼叫者必須有這兩個 Team。同一客戶編號已存在就更新名稱、電話、地址；聯絡人有字先覆寫備註。Type 和 Balance 不寫入。名稱剛好 39 字而且停在半個字，預覽標警告仍匯入。客戶編號不是一般編號、或電話是科學記號，標錯誤仍匯入。空白列略過。檔內重複編號、缺編號或名稱、超出欄位長度、編號屬於員工，該列不匯。檔案大於 10 MB 回 **422**。aqua 沒有這個按鈕 |
| `GET/POST/PATCH/DELETE /api/locations` | Admin |
| `GET/POST /api/qr/token/...` | Admin |
| `POST /api/attendance/scan` | Admin |
| `POST /api/attendance/scan/preview` | Admin |
| `GET /api/attendance` | Admin |
| `POST /api/attendance/manual` | Admin |
| `POST /api/attendance/{id}/void` | Admin |
| `GET /api/attendance/export/csv` | Admin |
| `GET /api/attendance/stats` | Admin |
| `GET /api/attendance-summaries`、`/{id}` | 辦公室帳號；只限自己 Team（其他 Team 的單筆回 403） |
| `GET /api/attendance-summaries/overview`、`/overview/stats` | 辦公室帳號；只計自己 Team |
| `POST /api/attendance-summaries/generate` | 辦公室帳號；只重算和清理自己 Team 的 unit。同時有另一個 Generate 在跑回 **409** |
| `GET/POST/PATCH /api/payroll-records` | Admin |
| `DELETE /api/payroll-records/:id` | `admin` 只可刪自己 Team 的紀錄；`superadmin` 可刪任何 Team |
| `POST /api/payroll-records/generate` | Admin；同時有另一個 Generate 在跑回 **409** |
| `GET/PATCH /api/notifications` | Admin |
| `GET /api/audit-logs` | Superadmin。可加 `search`，比對描述、使用者、IP、紀錄編號 |
| `POST /api/auto-checkout/run` | Admin（**手動** Day-end，不加 23:59 cron）；只簽退自己 Team 的 unit |
| `GET /api/auto-checkout/status` | Admin；只計自己 Team |
| `GET/POST/PATCH /api/staff-profiles` | Admin；只限自己 Team（含用員工編號直接讀寫薪資） |
| `POST /api/staff-shifts/attendance/scan` | Staff PIN + `can_take_attendance` |
| `POST /api/staff-shifts/attendance/scan/preview` | Staff PIN + `can_take_attendance` |
| `GET /api/staff-shifts/attendance` | Staff PIN + `can_take_attendance` |
| `GET /api/staff-shifts/clients` | Staff PIN。只回該員工可去的 Team 裡、已啟用的客戶。`q` 對編號或名稱。不存在的字不會變成新客戶 |
| `POST /api/staff-shifts/requests` | Staff PIN。`client_unit_id` 可空；有值時必須是該 Team 已啟用的客戶，否則 **422** |
| `GET/POST/PATCH/DELETE /api/student-profiles` | Admin；只限自己 Team（用學生 unit 的登記 Team 檢查，其他 Team 回 403） |
| `GET/POST/PATCH/DELETE /api/course-spus` | Admin |
| `GET/POST/PATCH/DELETE /api/course-skus` | Admin |
| `GET/POST/PATCH/DELETE /api/course-enrollments` | 辦公室帳號；只限自己 Team（含用報名編號直接讀寫） |
| `GET/POST /api/course-enrollments/{id}/purchases` | 辦公室帳號、自己 Team（堂費 top-up） |
| `GET/PATCH /api/tuition-invoices` | Admin。列表可加 `year`+`month`，或 CPA 用的 `date_from`+`date_to`（只填一邊回 422） |
| `POST /api/tuition-invoices/generate` | Admin；同時有另一個 Generate 在跑回 **409** |
| `POST /api/tuition-invoices/manual` | Admin（手動發票，建立即 issued） |
| `GET /api/tuition-invoices/next-no?location_id=` | Admin（預覽下一編號） |
| `POST /api/tuition-invoices/allocate-no` | Admin（實際取號） |
| `GET/POST /api/tuition-receipts` | Admin（列表／開收條；`receipt_no` 手打） |
| `GET /api/tuition-receipts/open-invoices` | Admin（未收齊 issued 發票） |
| `POST /api/tuition-receipts/{id}/void` | Admin |
| `DELETE /api/tuition-receipts/{id}` | Admin（只准 voided） |
| `POST /api/uploads` | Admin |
| `GET /api/uploads/{key}` | 無（UUID 路徑；上傳仍要 admin） |
| `GET /api/health` | 無。DB 連不上回 503 `Database unavailable`（細節只寫 log） |
| `GET /api/features` | 無（feature flags；`{"inventory": bool, "job_management": bool, "office_scan_billing": bool}`） |
| `GET /api/branding` | 無（per-server 品牌；`{"brand": "aqua"}`，見 §1.15） |
| `GET /api/job-lists` | 辦公室帳號（`user` 以上）或 Staff PIN（見下）。第一次讀而表是空時寫入預設清單。`JOB_MANAGEMENT_ENABLED=false` 時 **404** |
| `POST/PATCH/DELETE /api/job-lists[/{id}]` | Admin。同一清單名稱重複（不分大小寫）或活動代號重複 **409**；內置項目刪除、停用、改收費或改類別 **409**；類別下仍有活動時刪除 **409**；有員工用的職級刪除 **409** |
| `GET /api/jobs`、`GET /api/jobs/{id}` | 辦公室帳號（列表亦接受 Staff PIN，見下）；只限自己 Team（其他 Team 的單筆回 403）。列表可按 `client_id`、`entity_category` 篩選。`JOB_MANAGEMENT_ENABLED=false` 時 **404** |
| `POST/PATCH/DELETE /api/jobs[/{id}]` | Admin；只限自己 Team（搬去其他 Team 亦要有權限）。同 Team 編號重複 **409** |
| Staff PIN 可用的工時端點：`GET /api/job-lists`、`GET /api/jobs`、`GET /api/timesheets/access`、`GET /api/timesheets/settings`、`/api/timesheets/mine` 全部、兩個 history、`GET /api/timesheets/dashboard` | `TimesheetActor`：原有登入帳號，或 `APP_BRAND=cpa` 下以 Bearer 送出的 staff token。PIN 身分一律當 `user`，沒有 HR、管 Team 或審批權限，只限自己及登記 Team 的 Job。沒有已連結的帳號 **403**。連結帳號即使 `is_active` 為 false，PIN 工時仍可用；其他工時端點 **401** |
| `GET /api/timesheets/access` | 任何登入帳號。回自己的 Staff、`can_view_team`（Admin、HR、管 Team 職級或審批人）、`can_review_team`（Admin）、`can_hr_review`、Daily Timesheet 可選的 `staff`、報表可選的 `report_staff` 及 `teams` |
| `GET /api/timesheets/directory` | Admin。全公司 Staff 的姓名、編號、Team、職級、是否在職及有沒有登入 |
| `GET /api/timesheets/login-links` | Admin，只限自己 Team 的 Staff |
| `GET/PUT /api/timesheets/settings` | GET 任何登入帳號；PUT **Superadmin** |
| `GET /api/timesheets/history` | 同 `/mine` |
| `GET /api/timesheets/entries/{id}/history` | 本人，或在報表範圍內看得到該行的人，否則 **404** |
| `GET/POST /api/timesheets/mine`、`PATCH/DELETE /api/timesheets/mine/{id}`、`POST /api/timesheets/mine/submit` | 任何登入帳號。不帶 `staff_unit_id` 時是自己（未連 Staff **409**）；帶 `staff_unit_id` 時要是 Admin（自己 Team）或管 Team 職級（自己登記 Team 的員工），否則 **403**。Submitted／Approved 行修改或刪除 **409**；查詢期間最多 93 日。新增的行記 `entered_by_user_id`，代填、代改、代交另記姓名 |
| `GET /api/timesheets/report`、`/report/export`、`/review` | `scope=mine`：已連 Staff 的帳號，只見交給自己的行；`scope=team`：Admin（自己 Team）；`scope=all`：HR 及 superadmin 全部，Admin 自己 Team，管 Team 職級自己登記 Team，並加上交給自己的行；其他審批人見自己的行及交給自己的行；其餘 **403**。`status` 可為 `any`。`/report` 及匯出可加 `role_id`、`audit_grade_id`、`location_id`、`compliance`（`pass`／`pending`／`alerts`）。`/report` 分頁（每頁最多 500）；匯出上限 `CSV_EXPORT_MAX_ROWS`；`/review` 是舊端點，最多 1000 行 |
| `DELETE /api/timesheets/report/{id}` | **Superadmin**。刪除該行，歷史仍保留。其他角色 **403** |
| `POST /api/timesheets/review/approve`、`/query` | 該行審批人或管該 Team 的 Admin；不可審自己的行（**403**）；只可審 Submitted 行（**409**）；Query 必須寫備註（**422**） |
| `POST /api/timesheets/review/reopen` | 同上；只可重開 Approved 行（**409**），必須寫原因（**422**） |
| `GET /api/timesheets/hr/weeks`、`POST /api/timesheets/hr/review` | HR reviewer 及 superadmin，全公司。`/hr/weeks` 可加 `audit_grade_id`。只可覆核 Approved 行（**409**）；Query 必須寫原因（**422**）；覆核自己要開 `hr_can_review_own`（**403**） |
| `GET /api/timesheets/dashboard` | 範圍同 `/report` 的 `scope=all`。`location_id` 給 Admin（要是自己 Team，否則 **403**）及 HR；其他帳號只見自己的行（未連 Staff **409**）。可加 `role_id`、`audit_grade_id`。期間最多 366 日 |
| `GET/POST /api/invoice-jobs`、`DELETE /api/invoice-jobs/{id}` | Admin。CPA 發票行 JOB 下拉。同名（不分大小寫）POST 回已有列；刪除只移走選項，已印發票的字保留 |
| `GET/POST/PATCH/DELETE /api/inventory/...` | Admin（`admin`／`superadmin`，同其他 Admin 端點一致）；`INVENTORY_ENABLED=false` 時全部 **404** |
| `GET/POST /api/inventory/warehouses`、`PATCH/DELETE /api/inventory/warehouses/{id}` | Admin；被引用時 DELETE **409**（改為停用）；code 重複 **409** |
| `GET/POST /api/inventory/brands`、`PATCH /api/inventory/brands/{id}`、`GET/POST /api/inventory/categories`、`PATCH /api/inventory/categories/{id}` | Admin；品牌名重複 **409**；分類上層不存在／超過兩層／自己做上層／有子分類仲掛上層 **422**；同層重名 **409**；無 DELETE |
| `GET/POST /api/inventory/products`、`GET/PATCH /api/inventory/products/{id}`、`POST /api/inventory/products/{id}/generate-skus` | Admin；POST／PATCH 可帶 `skus`（一次過寫入，失敗全部唔寫）；code 重複 **409**；PATCH 移走仍被 SKU 使用嘅 option **409**；generate 撞 SKU code **409**（全部唔建立）、冇 options **422**；無 DELETE |

### 1.7 環境變數

**API** (`apps/api/.env`)

| 變數 | 預設 | 說明 |
| ------ | ------ | ------ |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Async 連線 |
| `DATABASE_URL_SYNC` | `postgresql+psycopg://...` | Alembic 同步連線 |
| `SECRET_KEY` | （生產必填） | JWT 簽名 |
| `QR_SECRET` | （生產必填） | QR token 簽名 |
| `SCAN_DEBOUNCE_SECONDS` | `3` | 防重複掃描秒數 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token TTL |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token TTL |
| `CORS_ORIGINS` | localhost | 逗號分隔的允許來源。跨來源時瀏覽器要讀到 `X-Total-Count` 才能分頁 |
| `ENV` | `development` | `production` 會啟用密鑰驗證 |
| `APP_BRAND` | `aqua` | 每台伺服器嘅品牌（runtime，`aqua`｜`cpa`；見 §1.15） |
| `LOGIN_RATE_LIMIT` | `5/minute` | 每個帳號的登入限流 |
| `LOGIN_SHARED_RATE_LIMIT` | `300/minute` | 同一來源地址的登入總上限。伺服器的 compose 沒有這項時用預設值。refresh（10/minute）及改密碼（5/minute）按帳號計；Web 的 refresh 遇 429、5xx 或斷線重試兩次，仍失敗也保留登入 |
| `SCAN_RATE_LIMIT` | `30/minute` | 掃描限流 |
| `REDIS_URL` | `redis://redis:6379/0` | Rate limit 共用儲存（多副本） |
| `INVENTORY_ENABLED` | `false` | Inventory 模組 runtime flag（§1.14）；`false` 時 `/api/inventory/*` 全 404、`/api/features` 回 `inventory: false` |
| `INVENTORY_ALERTS_ENABLED` | `true` | 低庫存提示 loop 開關；要 `INVENTORY_ENABLED` 都係 true 先生效 |
| `INVENTORY_INVOICE_OVERDUE_DAYS` | `30` | Inventory 發票過期日數 |
| `INVENTORY_ALERT_INTERVAL_HOURS` | `24` | 庫存提示 loop 間隔（小時） |
| `JOB_MANAGEMENT_ENABLED` | `false` | Job Management runtime flag（§1.16）；`/api/features` 回 `job_management`。CPA 和 CCTH 開 |
| `OFFICE_SCAN_BILLING_ENABLED` | `true` | QR、出勤、Summaries、Payroll、Services、Invoices、Credit Notes、Receipts。`/api/features` 回 `office_scan_billing`。CCTH 設 `false`，側欄隱藏這些頁，直接開網址回 Dashboard。CCTH 的 Dashboard 改顯示工時和更表總覽。CPA 和補習社保持開 |

**Web** (`apps/web/.env`)：`VITE_ATTENDANCE_API_URL` = `http://localhost:8000/api`（生產 image 在 build 時烘焙）

**Mobile** (`apps/mobile/.env`)：`EXPO_PUBLIC_API_URL` = `http://localhost:8000/api`（實體裝置請改用 LAN IP）

**生產伺服器** (`deploy/.env`)：詳見 §3 部署指南。

### 1.8 種子資料

執行 `python seed.py` 後會建立預設帳號與示範人員。

| 欄位 | 說明 |
| ------ | ------ |
| 預設帳號 | 使用者名稱與密碼見 `apps/api/seed.py`（**勿寫入公開文件**） |
| 角色 | `user`（被指派 Team 的日常資料）、`admin`（該 Team 的負責人：薪資含刪除、更表、自己 Team 的 `user` 登入帳號）、`superadmin`（全部 Team 的支援：全部帳號、Audit Logs、刪 Team、刪帳號） |
| 示範據點 | 例如香港分校（`HK-CWB`、`HK-MK` 等，以 `seed.py` 為準） |
| 示範人員 | 例如 `STAFF-001`（staff）、`STU-001`（student）；另含彙總／薪資測試資料 |
| Job Management 示範 | `python seed_job_demo.py <AFRC Excel>` 讀 Excel 第 5 和第 3 張，建立 Team Demo Team（`CCTH-DEMO`）、`CCTH-DEMO-*` Staff 和 Client（名稱後加 `(Demo)`）、`DEMO-*` Engagement、`demo.*` 登入和工時。只會取代自己建立的資料，舊版的 `CCTH`／`CCTH-*`／`ccth.*` 示範也會一併清走。本地時 admin 連到 May Wong、superadmin 連到 Kenneth Ho；資料庫不在 localhost 時要加 `--server`，這時不動 admin／superadmin，改由 `demo.may`、`demo.kenneth` 登入，所有 `demo.*` 共用一個隨機密碼（只印在畫面）。`--remove` 刪除整套示範 |

**生產環境務必在 seed 後立即修改所有預設密碼；公開文件請勿列出實際密碼。**

### 1.9 課程資料模型

課程資料採用 **SPU / SKU** 兩層結構，類似商品目錄：

| 層級 | 資料表 | 說明 |
| ------ | ------ | ------ |
| SPU | `course_spus` | 課程科目／課程家族（例如「小學數學」）。只有靜態描述，不含開班細節。 |
| SKU | `course_skus` | 具體可報名場次（例如「小學數學 P3 週二班」）。包含年級、時間、地點、容量、`price`、`billing_unit`（`monthly`／`yearly`／`per_session`）、`meeting_weekdays`。 |
| Enrollment | `course_enrollments` | 學生 unit 與 SKU 的報名記錄；支援 `active`/`completed`/`cancelled` 狀態與起訖日期。 |

#### 關鍵業務規則

- SPU 下可有多個 SKU；SKU 屬於唯一 SPU。
- SKU 可選掛載到 `locations`（`location_id`）。
- **計價在 SKU**：一班一種收法（月費、年費或堂費），單一 `price`。年費在報名開始月份出一次（冇開始日就喺 1 月），其他月份 Generate 唔會再出。
- 只有 `unit_type == student` 的 unit 能被報名；`staff`/`device`/`goods` 會回傳 422。
- 同一學生（`unit_id`）與同一 SKU（`sku_id`）同時只准一筆 `active`；第二筆在讀回傳 409。`cancelled`／`completed` 留低。離開後再 Join 開新報名；Back in class 重開舊報名（已有另一筆在讀則 409）。見 §5 ~~#M22~~。
- 刪除 SPU 時，若底下仍有 SKU，會因 `ondelete="RESTRICT"` 回傳 409；刪除 SKU 時若仍有報名記錄，同樣回傳 409。
- 刪除學生 unit 會 cascade 刪除其報名記錄；刪除 SKU 會限制於已有報名（`RESTRICT`）。

#### 對應前端

Web 管理後台於 `/attendance/courses` 為**班次優先**：

- 選 SPU → 選 SKU（或 Class 下拉）→ 該班名冊。
- 課程表在 Name 同 Subject 之間有 Team（Aqua 叫 Location），顯示 `course_spus.location_id` 的名稱，可以按這欄排序。Superadmin 睇全部 Team 時用這欄分辨同一編號屬於哪一隊。
- Class Offerings 表有 **In class** 欄：該班現正在讀（`status=active`）的學生人數。有容量時顯示 `人數 / 容量`。已 Leave class 的不計。Join／Leave／Back in class 後即時更新。
- 名冊掣名：**Join class** / **Leave class** / **Back in class** / **Renew**（月費、有結束日）／**Set end**（月費、Ongoing）／**Remove record**。按鈕英文；提示同確認框粵語。「Join a student」揀咗已在班嘅學生時個掣會變 **Top up sessions**（堂費）或 **Update**（月費）。
- **月費續報**：人仲喺 In class 時撳 **Renew**，同一筆報名把結束日拉長（預設下一個月最後一日，可改）。Ongoing（無結束日）用 **Set end** 設最後計費日。
- **結束日過後自動 Leave**：結束日 = 最後計費日（當日仍 In class）。香港日期**過咗結束日**之後，開名冊／GET／容量檢查／再 Join 前會自動變成 Left（資料庫 `completed`），唔再佔容量；已經出咗嘅單唔會改。員工撳 Leave 係 `cancelled`，之後 Generate 唔再計呢期。自動結束（`completed`）嘅月份如果未出單，遲啲 Generate 仍然會出（日期要重疊該月）。**Back in class** 若結束日已過，要先改新結束日。改日期唔會自動開單；去 Invoices 撳 Generate 先出該月單。每個月仍然係成個月費，發票印月份（如 Sept-26），唔印日數。
- **堂費再收（top-up）**：喺「Join a student」揀返已經喺班嘅學生，個掣變 **Top up sessions**，唔用 Renew。填加幾多堂 → 新增一筆 `enrollment_purchases`（每筆分開出單，舊記錄保留）；購買價用報名價 → 班價 → 空（出單時先定）。表單結束日遲過現有結束日會順便 PATCH `end_date` 延長計費窗（ongoing／無結束日唔郁；開始日唔改；結束日早過現有唔會縮短，要縮用 Edit），表單下面會預覽計費窗結果。開始日即該筆 `purchased_at`：唔可以早過報名 `start_date`（前端鎖掣，後端 422）；留空用今日，今日早過開始日則用開始日。同一 `purchased_at` 同堂數已有購買時彈確認框。`POST /course-enrollments/{id}/purchases` 會寫 audit log。
- **購買紀錄**：Sessions 欄撳一下喺該行下面展開「Purchase history」表（日期 · 堂數 · 價 · billed/unbilled · 備註＋總數／未出單堂數），可同時展開多行；堂費班 **Edit** 對話框都有同一個表（`EnrollmentPurchaseHistory.vue`）。
- **Join a student 提示**：已在班學生時表單下面只顯示一行狀態（堂數、計費窗、會唔會延長）；只有真正阻擋（開始日太早、滿位、班停用）先另顯示錯誤行，「請填堂數／請揀學生」只放喺掣嘅 title。
- **月費在讀學生改 window**：「Join a student」揀已在班學生 → 個掣變 **Update**，自動填返現有開始／結束日同價錢；撳落去 PATCH 該筆報名嘅 `start_date`／`end_date`／`unit_price`，唔會開新報名。列上嘅 **Edit** 照用得。
- **已在班學生唔佔新位**：揀已在班學生時容量（In class 人數上限）唔會鎖掣；只在揀新學生時先檢查。
- 名冊新增學生時填 **Start / End** 日期；列上可改日期並 Save（不必刪掉重報）。留空 End = Ongoing。
- 學生搜尋仍為分頁（`page_size: 20`）+ 伺服器搜尋，不是一次載入全校。
- SKU 表單含計價單位（月費／年費／堂費；CPA 的堂費顯示為 One-off (一次性)）、上課日（Mon–Sun，僅供顯示）與負責教師（`staff_id`）。
- 堂費班名冊有 Sessions 欄顯示購買堂數與 unbilled chip；堂費出單主要經 Manual invoice 結算未出單購買（私補），Generate 亦會補收。

### 1.10 學費發票

學費與員工薪資類似：選月份 → Generate → 再改狀態。**不要**把 Vuexy `/apps/invoice` 當成真實帳單。

| 層級 | 資料表 | 說明 |
| ------ | ------ | ------ |
| Invoice | `tuition_invoices` | `kind = tuition` 時，補習社一學生一曆月一張。CPA 按服務的 Team 分，同一學生同一月份每個 Team 一張。未出草稿的唯一鍵是 `(unit_id, period_start, period_end, location_id)`（062）。`kind = manual` 為手動發票（`unit_id` 可空、`manual_student_name` 給 walk-in）。狀態 `draft` / `issued` / `paid` / `void`。發出後有 `invoice_no`（字串）與 `issued_at`，編號**每中心獨立系列**（`location_id`），唯一鍵 `(location_id, invoice_no)`。`total < 0` 視為 credit note。`payable_to_name`／`payee_name` 印喺退款單（CHEQUE PAYABLE TO / NAME）。Credit note 可選 `source_invoice_id` 連回原收費單，只帶資料，不改原單金額或狀態（070）。 |
| Line | `tuition_invoice_lines` | 出賬當下快照 SKU 代碼、中文名、`billing_unit`、單價、數量、金額；手動行另有 `month_label`。 |
| Purchase | `enrollment_purchases` | 堂費購買記錄：堂數、單價（可空＝出單時先定，私補）、購買日、`billed_invoice_line_id`；出單後與發票行雙向連結。 |

#### 產生規則

- `POST /api/tuition-invoices/generate?year=&month=`：可加 `location_id`。冇揀 Team 時，superadmin 出全部，admin／user 只出自己被指派的 Team。納入該月與 **active** 或 **completed**（讀完／自動 Leave）報名日期視窗重疊的列；跳過 cancelled（員工 Leave）、完全落在該月外、未啟用 SKU；月費行另跳過 SKU `price` 為空（堂費不受 SKU 價限制，價錢在 purchase）。補習社的單跟客戶登記 Team，一個學生一個月一張。CPA 的單跟服務項目的 Team（`course_skus.location_id`），客戶只用來決定計誰；同一個客戶同一個月份可以有多張，每張一個 Team。已開在登記 Team 的草稿，再 Generate 時會把該服務的行搬到服務 Team；已經 Issue 的舊單不搬。CPA 只選一個 Team（或 admin／user 自動限在自己 Team）時：舊草稿上其他 Team 仍然有效的行保留，等該 Team 或全部 Team Generate 才搬；搬走時會改動或刪除另一個 Team 的草稿。`needs_credit_note` 只列選定 Team 的 issued／paid 單，並用客戶所有 Team 的有效報名判斷是否已停。
- 已 `issued`／`paid` 的該月發票跳過；`draft` 可重產（替換行項目）。沒有有效報名的 `draft` 會刪除。
- **未 Paid 可 Edit**（`draft`／`issued`）：PATCH `lines` 重算 `total`，編號預設不變。Generated 行保留 `enrollment_id`／SKU，避免 Edit 之後可以刪走仍有帳單的報名。Edit **不會**改 Courses：唔會改班價、學生價錢、入班日期，亦**不會** Join class。在單上 Add a class 只係多一行收費，名冊同 In class 人數不變。要入班必須去 Courses 撳 Join class，再 Generate。堂費 package 原本無價時，第一次出單寫入的 fee 會記在該次購買（`enrollment_purchases.unit_price`），唔係改 SKU。`paid`／`void` 連編號、備註、開單人、行項目都唔准改 → 422。例外：`payable_to_name`／`payee_name` 即使已 Paid 仍可改（補印退款抬頭）。Paid 之後用負數 Manual invoice（credit note）或先 Void receipt 變返 Issued。
- `void`：PATCH 不能改回 draft。再 Generate 時，若仍有重疊的 active 報名則復活成 draft（清走舊 `invoice_no`／`issued_at`，再 Issue 派新號）；若已無有效報名則保持 void。要張單唔出返嚟：**先 Leave class／改 Courses，再 Generate**。
- `DELETE /tuition-invoices/{id}`：只准 `void`；有 posted receipt 連結 → 409；否則刪非 posted 連結再刪單，編號釋放。
- `DELETE /tuition-receipts/{id}`：只准 voided receipt；posted → 422。Void 後 Remove 先可以重用收條編號。
- 兩人同時 Generate 撞唯一約束回 **409**（不是 500）。
- **堂費** = `enrollment_purchases` 中 `billed_invoice_line_id` 為空（或所連行屬 void/本期重產）且 `purchased_at <=` 月末的購買，每條一行、行與 purchase 連結防止重複收費；月費每 enrollment 一行，數量 1。年費同樣一行數量 1，只在開始月份（冇開始日就 1 月）出。CPA 手動發票行的第一欄係 JOB，可以留空。空白不會彈出建議；開始打字才列出這個 Team 已有的名稱。打新字只留在這一行，不會加入清單。清單仍然可以刪除，舊單保留已寫低的字（`invoice_job_options` 每個 Team 一份），Aqua 仍然係月份。手動發票可以只 Save（淺紫色），不必列印。補習社同 CPA 都有。列印版本只在 CPA 問；補習社 Save & print 直接列印。CPA 手動發票 Esc 關閉並放棄未儲存內容。Remark 1、明細、Remark 2 貼住，明細變多時 Remark 2 先向下。價錢欄夠放負號加 6 位數字。Add Item 的堂費顯示 One-off。發票列表第二行顯示開單日期（`issue_date`，沒有就用 `period_start`），金額在同一欄最上面，狀態在金額下面，補單標籤在狀態下面一行。Aqua 列表仍顯示計費期間。服務和更表模板同樣每個 Team 一份。CPA 收條列印用 debit note 同一版面，標題係 OFFICIAL RECEIPT。
- 發票編號：Issue 或 Manual 建立時按 `location_id` 從 `invoice_counters` 取下一號。`invoice_no` 係字串，但純數字會當整數推進該中心 counter，自動派號跳過已佔用號碼。上限按 `APP_BRAND`：`aqua` 維持 **1–999999**；`cpa` 放到 PostgreSQL INTEGER 上限 **2147483647**，所以可以手打 `202611001` 呢類 YYYYMM####（`2026110001` 都入到）。唔用 9999999999，因為 `invoice_counters.next_no` 係 INTEGER，超過 2147483647 要改欄位。帶字母或斜線嘅編號（例如 `KYS003/0404/26`）唔當數字，唔會推進 counter。手打一個大數字之後，下一張自動編號會跟住嗰個數，唔會自己變返下一個月份。
- Web：`/attendance/invoices` 只顯示收費單（`total >= 0`）；`/attendance/credit-notes` 只顯示退款單（`total < 0`）。兩邊共用 `InvoiceListPage`。列表 Manual 標在發票編號下面。長 Team 名稱留在 Client 欄，不蓋住 Manual。Status 和 Total 同一欄；按該欄以金額排序。CPA 欄名是 Total / Status，上為金額、下為狀態；補習社欄名是 Status / Total，上為狀態、下為金額。CPA 的收條編號只在展開明細的右上角顯示（`Paid, Receipt no. …`），搜尋仍可用收條編號；補習社仍顯示在發票編號下面。CPA 明細的 Period 只顯示月/年（`12/2026`），欄名用 Staff、Billing，堂費顯示 One-off；補習社明細仍顯示完整日期、Teacher、How billed 和 Per class。Actions 一列兩個按鈕。CPA 列表不顯示 Staff 欄；補習社仍顯示 Tutor 欄。補習社列表仍選月份或 All months。CPA 列表改用 Date 由至（`issue_date`，沒有就用 `period_start`），打開預設 This month，快捷與 Job Management 相同並多 All dates。Generate 仍要選 Bill month。兩邊都可按 Client 篩選，名單用該 Team 的 Scan locations，不用 Registered location。Staff 名單同樣來自 Staff Management，只留 Scan locations 包含這張單 Team 的人。統計卡跟目前列表；點 To collect 只留 Draft 和 Issued；點 Paid 只留 Paid；點 Bills、Invoice amount 或 Credit notes 回到全部。Export 下載目前篩選列。收費單：Generate → Issue / Mark paid / Edit / Void。退款單：Manual credit note、列印退款單（REFUND REQUEST + REFUND ACKNOWLEDGEMENT）。從已付發票開 Credit note 會帶入客戶和明細，並記下原發票。新開的 Credit note 保留原 Price，Qty 乘 -1。舊單仍是負數 Price、正數 Qty。New credit note 可選原發票，可不選。原發票金額、狀態、To collect、收條不變。Issue 後自動開列印；手動發票可選學生並一鍵加入其未出單堂費 package。Courses 名冊掣名 **Join class / Leave class / Back in class / Remove record**；hint 同確認框用粵語。

#### 手動發票

- `POST /api/tuition-invoices/manual`：可帶 `source_invoice_id`。只准 Credit note 使用；原單必須是未取消的收費單，而且同一客戶、同一 Team。列表、詳情、列印顯示原發票編號；原發票展開列顯示已連結的 Credit note。自由行項目；行上加 `purchase_id` 可結算堂費購買（私補主路徑）— 行上打的 `fee` 就係實收價（購買可無價），堂數永遠用 purchase 嘅數量；建立即 `issued` 並派號，可列印、之後 Mark paid / Void。新 Credit note 用正數 `fee` 和負數 `qty`。舊單仍可用負數 `fee` 和正數 `qty`。兩者不能同時為負。綁 `purchase_id` 嘅行不准負數 fee 或 qty。新單預設行數同上限嚟自品牌：`aqua` 開 1 行、最多 5 行（同之前一樣）；`cpa` 開 1 行、最多 100 行。列印：`aqua` 用現有學費發票（補到 5 行）；`cpa` 用 DRJ debit note（BILL TO 名稱一行、地址下一行，地址太長會在逗號後面換行，同一段地址不會被拆開，名稱不附編號，DN NO 係客戶編號/單號/年份，日期係日/月/年，描述、金額、總額係單上資料）。信頭用內置 letterhead PNG（約 52mm 高），logo 在左、信頭在右。DN NO 同 DATE 從頁面右緣向左約 15mm。頁尾仍是 SVG。列印時頁面高度略短於 A4，頁尾留在第一頁。付款方法讀 DRJ Team 的 `details.bank_invoice`，沒有時仍讀 `invoice_payment`。`**文字**` 印成粗體，冇填就留提示。列印視窗按這張單的 Team 只顯示該公司的 Version 1 和 Version 2。Team code 或名稱係 ABC 用 ABC；code 係 `E.CPA`／`ECPA`，或名稱含 E.CPA、Eternity，用 E.CPA；code 或名稱係 DRJ 用 DRJ。對不到 Team、沒有 Team，或該公司 Team 找不到，就用 DRJ。DRJ 按鈕讀 Team code 或名稱係 DRJ 的 Extra Details，信頭圖仍然用內置 DRJ 圖。ABC 按鈕讀 Team code 或名稱係 ABC 的已上傳 logo 同信頭。付款說明讀該公司 Team 的 `bank_invoice`，沒有時仍讀 `invoice_payment`。`**文字**` 印成粗體，ABC 同 DRJ 一樣。ABC 付款說明行高是 1.8。Remark 2 是 8.5pt，行高跟到期句一樣是 1.35。到期句維持 9pt。ABC 的 DEBIT NOTE 標題是 16pt。信頭文字下面有一條灰色漸層橫線。簽名公司名用 Times New Roman、12px，簽名線距公司名 28mm。Remark 1 下拉可插入 `Being professional fee for the following:`。ABC 信頭仍讀 `letterhead_name`、`letterhead_address`、`letterhead_contact`。E.CPA 以 ABC 版面為底，信頭圖用內置 Eternity logo，地址和電話讀 `letterhead_address`、`letterhead_contact`，字級跟 Information for Remittance 一樣是 9pt。E.CPA 信頭下面不印灰色漸層橫線。E.CPA 匯款行高是 1.4，ABC 付款說明行高仍是 1.8。DEBIT NOTE 放在 Bill to 和地址下面。付款印 Information for Remittance，讀 `invoice_beneficiary`、`invoice_account_no`、`invoice_fps_id`、`invoice_bank_name`、`invoice_branch_address`、`invoice_bank_code`、`invoice_swift`。簽名讀 `invoice_signatory`（例如 Eternity CPA Limited）。E.CPA 簽名線闊 80mm，公司名靠左，線下右側印斜體 Authorised signature。ABC 簽名線闊度仍跟簽署公司名稱。Version 1 和 Version 2 跟 ABC。ABC 仍然把 DEBIT NOTE 放在 Bill to 上面，仍然印 `bank_invoice`，不印 Information for Remittance。客戶、Attn、地址、明細仍然係這張單。信頭文字讀 `letterhead_name`、`letterhead_address`、`letterhead_contact`；標題在 Bill to 上面；D/N no. 直接印發票編號；日期係 `November 2, 2026` 呢種寫法；Attn 印 Client 的 Contact person name（`emergency_contact_name`），留空不印。CPA 表單把這欄叫做 Contact person；補習社仍叫 Emergency contact。Bill to 公司名、Attn 人名、地址的左緣對齊，地址跟住人名下面，門牌範圍（例如 27-29）不會被拆開。Remark 1 在空行之前，然後先空一行先至印明細，明細最後再空一行，再補到 8 行，唔再拉高成頁，金額貼住說明最後一行。簽名線留在第一頁，闊度跟簽署公司名稱，名稱同線之間留位簽名。ABC 用 Times New Roman，正文 11pt，行距比 DRJ 疏。Amount 欄 34mm，總額同明細同一字級。明細上下空行係半行。Total 行上方有橫線，左邊寫 TOTAL，金額欄印幣種符號加數字。到期句同匯款說明之間多空一行。明細多過 8 行先再加高。`annual_return_deadline` 不再用於列印，欄位仍留在資料庫，舊單唔會抄去 Remark 2。Remark 2 預設空白，表單可從下拉選 Annual return reminder 插入固定英文，日期由用戶改空白。ABC 的 Remark 2 在表格下面，文字靠左。有說明但金額係 0 的行，Amount、Version 2 的 Price 同 Qty 都留空，唔印 `-`。說明換行用較密的行高，簽名線留在第一頁。Version 2 同樣加 Price 同 Qty；頁尾唔再印 DRJ 圖，改印 `This debit note is due on presents.`、該 Team 的 `invoice_payment` 同 `invoice_signatory`。退款單兩邊都用原本嘅 credit note。
- 幣種／備註（Migration **056**）：`tuition_invoices.currency`（`String(3)` NOT NULL 預設 `HKD`；schema 白名單 HKD／USD／CNY／EUR／GBP／SGD／JPY，其他 422）同 `top_notes`（Remark 1，可空；`notes` 即 Remark 2）。Manual create／PATCH 可帶兩者，PATCH 只准喺行項目可改嘅狀態（`draft`／`issued`）改。CPA 的 Edit 可以改 Date（`date`，寫入 `issue_date`，列印跟這個日期）；credit note 的計費日跟住改，普通發票的 Bill month 唔會跟住改。Invoice no. 在 Edit 仍然不能改。已付款或已取消不能改日期。Generate 出嚟嘅單一律 HKD；由發票開 credit note 時前端預填原幣種。Web 只有 `invoicePrintTemplate === 'debit-note'`（CPA）先見 Currency、Remark 1（底部 Remark 改叫 Remark 2）同列印版本選擇；金額一律用 `formatInvoiceMoney(value, currency)`（符號 HK$／US$／RMB／€／£／S$／JP¥，兩位小數），列表統計卡用 `formatMoneyByCurrency` 按幣種合計（HKD 先、其後跟清單次序）。CPA 四格是 Bills、Invoice amount（未取消單合計）、Paid、To collect。Aqua 仍然是 To collect、Paid、Drafts、Bills。統計卡底下只留月份（或 All months），不重複 Team 名稱；頁頂副題同 Team 篩選仍然有。CPA 手動發票只有 **Add line** 和 **Space**。Add line 留空（沒有說明、價錢、數量）會存成價錢 0 的空行，列印高度同正常行；打了說明和價錢就係費用。**Space** 列印成半行高（3.3mm），用來隔開上一項，加新行或加堂不會蓋掉它。Aqua 的空行仍然不儲存。Credit note 不會帶這兩種行。DRJ debit note 列印：正數標題係 DEBIT NOTE（CREDIT NOTE、OFFICIAL RECEIPT 保持）。DESCRIPTION(S) 靠左，AMOUNT 靠右。表身先空一行再印描述，明細格補到 8 行，多過 8 行先再加高，說明換行用較密行高。金額貼住該行最後一行文字。Remark 1 在明細第一行。Remark 2 在表下左側，Total 貼住金額欄下緣，Remark 2 唔會把 Total 推低；Method of payment 在 Remark 2 下面。`AMOUNT (符號)`、`Total 符號`跟單幣種；真實行金額（Version 2 連單價／數量）為 0 留空，空白補行維持空白。列印前彈出 `InvoicePrintVersionDialog`：Version 1 Full（DESCRIPTION／AMOUNT）、Version 2 `detailed`（DESCRIPTION／PRICE／QTY／AMOUNT）；`window.open` 必須喺版本按鈕 click 內同步呼叫。
- `PATCH /api/tuition-invoices/{id}`：未 Paid 可改 `lines`／notes／staff／退款抬頭；Generated 行會保留 `enrollment_id`／SKU。Paid 或 Cancelled 連編號、行項目都唔准改 → 422，但 `payable_to_name`／`payee_name` 仍可改。
- purchase 檢查在派號**之前**：購買須存在、屬所選學生、未被出單；失敗不消耗編號。void 手動發票後其 purchase 回復可出單。行項目 GET 會帶 `purchase_id`（如該行結算咗一條購買），Edit 要原封交返去，唔好拆咗連結。

#### 尚未做（刻意延後）

| 項目 | 現況 | 見 |
| ------ | ------ | --- |
| ~~堂費扣公眾假期~~ | 2026-09-04 已失效：堂費改為報名時輸入 `purchased_quantity` 一次性收費，不再按出勤∩上課日計算 | §5 ~~#M23~~ |
| ~~下學年重報同一 SKU~~ | 2026-10-02 已做：同時只准一筆在讀（`a4e8c1d9b6f2`） | ~~#M22~~ |
| WhatsApp／對外發送發票 | 僅後台狀態流 | **#M24**（§5） |
| Vuexy `/apps/invoice` | 模板假資料，不要當產品 | **D5**（§5） |
| ~~ERP／家具庫存不在本 repo 做~~ | **2026-10-27 推翻**：已落地為 Inventory 模組（runtime flag `INVENTORY_ENABLED`），見 §1.14 | ~~#F1~~ |

完整 schema 見 §10。

### 1.11 學費收條

收條係真實收款紀錄，**唔係**發票本身。一張 posted 收條可以結算一張或多張 `issued` 發票，並把那些發票標成 `paid`。

| 層級 | 資料表 | 說明 |
| ------ | ------ | ------ |
| Receipt | `tuition_receipts` | 每中心 `(location_id, receipt_no)` 唯一。`receipt_no` **由職員手打**（2026-09-24 起不再自動派號，已刪 `GET /tuition-receipts/next-no`）。狀態 `posted` / `void`。`adjustments` JSON 可加額外加減行，實收 = 發票合計 + adjustments。 |
| Link | `tuition_receipt_invoices` | 收條與發票的結算列；`is_posted=true` 時一張發票只能掛一張有效收條。 |

#### 流程

- Web：`/attendance/receipts` 列表；`/attendance/receipts/new` 開新收條（可從發票 Mark paid 帶入 `invoice_id`）。
- `POST /api/tuition-receipts`：必填 `receipt_no`、`paid_by`、`receipt_date`、`invoice_ids`；金額須等於所選發票合計 + adjustments，否則 422。撞號 409。
- `POST .../void`：收條變 void，連結 `is_posted=false`，發票回復 `issued`（可以再開收條或改發票）。
- `DELETE`：只准 voided；posted → 422。Remove 之後同一個收條號可以再用。
- 列印：Official Receipt；負數金額標題為 CREDIT NOTE。
- 幣種：一張收條只可合併**同一幣種**嘅發票，否則 422 `All invoices on a receipt must use the same currency`；`tuition_receipts.currency`（`String(3)` NOT NULL 預設 `HKD`）由發票帶出並隨 response 返回。新收條頁混幣顯示警告並禁止提交；收條列表統計卡按幣種合計；非 HKD 收條列印總額加幣種符號。

### 1.12 員工更表

簡化版 Teams Shifts。Admin 可以直接排更；員工用**員工編號（CPA 品牌用 Employee ID）+ 6 位 PIN** 登入獨立頁自己交申請，管理員批准之後先寫入正式更。**純記錄**：出勤、Summaries、Payroll 唔讀呢啲表（2026-10-02 上線）。

| 層級 | 資料表 | 說明 |
| ------ | ------ | ------ |
| 模板 | `shift_templates` | 名稱、開始／結束時間、顏色 `#RRGGBB`、`sort_order`。`location_id` 可空（072）：空白表示每個 Team 共用。 |
| 更 | `shifts` | 一行 = 一個 staff unit 喺某日某分店嘅一更。`title`／`color`／時間喺儲存時由模板**複製**，改／刪模板唔會改舊更（`template_id` SET NULL）。記錄 `created_by_id`／`updated_by_id`。 |
| 申請 | `shift_requests` | 員工提交、未入正式更表。`status`：`pending` / `approved` / `rejected` / `cancelled`。可選 `client_unit_id`（該 Team 已有的客戶）。批准後 `shift_id` 指向新建嘅 `shifts` 行，客戶一併複製。 |
| PIN | `staff_profiles.shift_pin_hash` | 只存哈希。明文只喺管理員按 Generate / Reset 嗰一下顯示。 |

#### 規則

- 只可以排俾 `unit_type=staff`；`end_time` 必須遲過 `start_time`（**過夜更未支援**，P2）。新增／修改更、模板、員工申請的 Start / End 用文字輸入 `HH:mm`。欄位只接受數字和一個冒號，字母會被拿掉。可打 `9:00` 或 `1600`，離開欄位補成 `09:00` 或 `16:00`。欄位右側時鐘打開 24 小時的 Hour / Minute 下拉，選完寫回 `HH:mm`，沒有 AM／PM。不再用瀏覽器原生時間框。Location 營業時間仍用原生時間框，見 §5 #L21。
- Admin 直接開更：同人同日可以有多更；時間重疊只喺 UI 提示，後端唔擋。新增／修改視窗 Notes 下面、Cancel 同一行可以選客戶，規則同員工申請一樣：必須是這個 Team 已有的客戶，空白可以儲存。
- 模板清單：管理員 Shifts 頁頂只顯示 Templates 數量，不再一次列出全部模板。Add shift、格仔一撳選單、Templates 對話框和員工 Request a shift 都用可搜尋的單欄清單。員工頁 Shift Schedule 可搜尋員工。Pending staff requests 可搜尋員工、日期或客戶。
- 員工申請：可以係過去日期（忘記交可以補）。地點必須係註冊地點或可打卡地點；唔可以同自己已確認嘅更、或其他 pending 申請重疊（409）。`unit_id` 來自登入 token，唔接受客戶端傳入。已確認嘅更員工唔可以改或刪。客戶可選：`GET /api/staff-shifts/clients?location_id=&q=` 只列該 Team 已啟用客戶，可打編號或名稱。`client_unit_id` 不是這個 Team 的客戶、已停用、或根本不存在，回 **422**。空白可以提交。
- 登入：`POST /api/staff-shifts/login`，body `{code, pin}`。只限 active staff。員工紀錄停用回 **403** Staff record is inactive。連結帳號的辦公室登入關掉不影響 PIN。Cookie 叫 `staff_shift_access`，同 admin 嘅 `attendance_access` 分開，約 12 小時，冇 refresh。呢個 token 唔可以呼叫 `/api/shifts` 寫入。
- 登入編號：`APP_BRAND=cpa` 時 `code` 只比對 `staff_profiles.employee_id`（不分大小寫、去頭尾空白），`aqua` 比對 `units.code`。CPA 儲存 Employee ID 時不分大小寫重複回 **409**；未填 Employee ID 時 `POST /api/staff-profiles/{id}/shift-pin` 回 **422**。限流按登入編號用 `LOGIN_RATE_LIMIT`，同一來源用 `LOGIN_SHARED_RATE_LIMIT`。登入回應及 `/me` 帶 `employee_id` 和 `has_timesheet_access`。`has_timesheet_access` 只看有沒有連結帳號，不看該帳號的辦公室登入是否開啟。
- **Mobile 員工掃碼**（Migration **050**）：同一個 staff token 可以登入 mobile app。`staff_profiles.can_take_attendance`（預設 true，舊員工 migration 後都係 true）決定員工可唔可以用 app 掃其他人嘅 QR 打卡；Admin 喺員工資料嘅「Can take attendance (mobile scanner)」checkbox 取消。被停權員工 `/api/staff-shifts/attendance/*` 全部 403。掃碼地點必須係**該員工**嘅註冊／可打卡地點（`allowed_location_ids`，403「Location not allowed for this staff」），之後仍過被掃 unit 自己嘅 scan_locations 檢查。員工掃嘅事件記 `attendance_events.recorded_by_unit_id`（`recorded_by_user_id` 為空），CSV export 多一欄。`GET /api/staff-shifts/attendance` 只回**今日（香港日）由該員工掃**嘅紀錄，冇手動更正／作廢權限。
- 批准：`POST /api/shift-requests/{id}/approve` 複製一行入 `shifts`（連 `notes` 同客戶），`created_by_id` 係批核嘅 admin。申請日期已過仍然可以批准。拒絕可填原因，員工喺自己頁睇到。批核前申請清單顯示 Notes；批准後更表同員工頁都顯示 Notes。被拒的申請員工可以刪走，批核清單只保留 pending。補習社同 CPA 都是這樣。
- 員工 `DELETE /api/staff-shifts/requests/{id}`：pending 取消，rejected 也可以刪走。其他狀態回 409。
- 模板預設屬於一個 Team。Superadmin 可以建立沒有 Team 的共用模板，每個 Team 的更表和員工申請都看得到。Team Admin 可以改自己 Team 的模板，不能改共用模板。`GET /api/shift-templates?location_id=` 回該 Team 的模板加上共用模板。
- `GET /api/shifts?start=&end=` 包頭包尾，最多 62 日；`location_id` 只篩更嘅分店。
- `POST /api/shifts/copy-week`：`source_week_start`、`target_week_start` 必須係星期一；目標週已有「同人同分店同日同時間」嘅更、或員工已 inactive → 跳過；回 `{created, skipped}`，重複撳唔會抄多份。

#### Web

**Admin**（`/attendance/shifts`）

- 週視圖：行 = 註冊喺／可以喺該分店打卡嘅 active staff，加上該週已有更嘅人；欄 = 星期一至日，標題顯示當日更數同時數；員工名下顯示週時數。
- 頁頂「Pending staff requests」先至係員工申請。Approve 先入下面嘅正式週表；Reject 可留一句原因。未批嘅申請唔會出現喺列印、CSV、複製上週。新增／修改更的客戶欄在 Notes 下面，跟 Cancel 同一行。
- 週格顯示客戶編號同名稱。

**員工**（`/staff/shifts`，唔入側欄；admin 登入頁有 Staff shift login）

- 英文介面，粵語（繁體）只作提示，文案喺 `apps/web/src/utils/shiftStaffCopy.ts`。登入卡標題是 Staff sign in，有 Office sign in 返回辦公室登入頁。用員工編號（CPA 品牌用 Employee ID）+ PIN 登入，上面只睇到自己嘅週。辦公室 `is_active` 關掉不影響 PIN 登入。員工紀錄停用時 PIN 登入回 **403** Staff record is inactive。實心色塊 = Confirmed（已確認）；虛線 = Pending（待確認），可以 Cancel。忘記交可以補過去的日子，交了仍要等辦公室批准。申請視窗 Notes 下面、Close 同一行有 Client：先選 Team，再點名單或輸入編號／名稱。打了對不到的字不能提交。
- 個人週曆下面有 **Shift Schedule**（`GET /api/staff-shifts/team-week`）：只讀，同一週，只顯示自己所屬 Team（登記地點或可打卡地點）的已確認更，包括同事。其他 Team 的更、待批申請、新增／匯出／複製都不在這頁。
- PIN：員工編輯框 Generate shift PIN / Reset shift PIN。儲存員工之後先可以產生（CPA 品牌還要先儲存 Employee ID）。CPA 的 Staff 列表有 Employee ID 欄，表單欄位下常駐提示；有 PIN 但 Employee ID 空白時列表及表單顯示警告；顯示 PIN 的框同時列出 Employee ID。明文只顯示一次，要即場交俾員工。
- CPA 品牌且 `jobManagement` 開啟時，左側（900px 以下在上方）有 Job Management 和 Shift 導覽，見 §1.16。

Admin 週表其餘操作：

- 撳格仔 → 模板選單一撳加更（冇模板就直接開表單）；撳更 → 編輯／刪除。
- 拖放搬更（改人或改日）；按住 Ctrl／Alt／⌘ 拖放 = 複製。
- 週次同分店寫入 URL（`?week=YYYY-MM-DD&location=`），重新整理或分享連結保留畫面。
- 「Export」→「Print…」開列印對話框，或下載 CSV（UTF-8 BOM）。
- 期間：**Week**（目前週）／**Month**（揀月份；預設為目前週所屬月份，即包含星期四嗰個月）。月份會另外載入該月嘅更（仍跟分店篩選）。
- 版面：**Week grid**（全部人一張，A4 橫向，只限 Week）／**Personal schedule**（每人一張 Time Record Sheet，A4 直向）。欄位固定七欄，方便一頁放完：Date（星期 + 日/月/年）、Shift、Client ID（有編號印編號，否則印名稱）、Time、Location (ENG)、Hour (*)、Note。Month 會喺每個星期日後加「Week total」小計。抬頭係 Time Record Sheet，下面一行 Month ended 加期間。
- 揀印邊啲人：全部顯示中嘅員工／只印該期間有更嘅員工／自己揀（可多選）。員工名旁邊嘅列印掣 = 直接揀咗嗰個人 + Personal schedule；想印佢成個月就喺對話框轉 Month。
- 開關（switch）：備註、休息日（Off）、每人一頁、簽名欄（員工簽名確認報更）。版面同開關會存喺瀏覽器 `localStorage`（`aqua.shiftPrint.prefs`），每部機記住自己嘅預設，例如簽名欄一直開住。揀「All locations」時每更會顯示分店。

### 1.13 出勤彙總與薪資

Summaries / Payroll 嘅月度流程。學費發票係**另一套**按月 Generate 流程（`POST /api/tuition-invoices/generate`），唔讀打卡、唔寫 `payroll_records`——見 §1.10；**唔好**把 Vuexy `/apps/invoice` 當學費系統。

#### 資料流

```text
attendance_events（原始打卡）
        │  POST /attendance-summaries/generate?year=&month=（手動，僅該月）
        ▼
attendance_summaries（每人每天一行，持久化於 DB）
        │  GET /attendance-summaries/overview（瀏覽月份時讀取）
        │  GET /attendance-summaries（單人每日明細）
        ▼
Summaries Web UI（總覽 → 明細）
        │  POST /payroll-records/generate?year=&month=
        ▼
payroll_records（每人每月一筆；聚合 slots 並依薪資率計算金額）
```

瀏覽 Summaries 只讀 DB，**唔需要**每次入頁面都 Generate——該月有新打卡或要重算時先手動觸發。

#### 工時／OT 計算規則

- 以當日**首次 check_in** 與**末次 check_out** 計算；時間四捨五入到 **15 分鐘槽**（1 slot = 15 min = 0.25h；<7.5 分捨、≥7.5 分入）。
- OT = 超出該據點 `business_hours[weekday]` 嘅部分（開門前簽到或關門後簽退）；未設定營業時間全部算常規。**唔要** `standard_hours_per_day`，OT 完全由 `business_hours` 決定。
- **唔扣午休／Break**——`lunch_minutes` 參數存在但從未使用，`total_break_minutes` 永遠係 0；會令薪資多計（已知缺口 #H6，見 §5）。
- `regular_slots`／`ot_slots` 為計薪來源；hours = slots × 0.25。日工時：`total_slots = (check_out_slot − check_in_slot) / 15min`；`ot_slots = max(0, open − in_slot) + max(0, out_slot − close)`；`regular_slots = total − ot`。
- 雙次 check_in／check_out 全部允許，計算只取首次／末次。忘記簽退用日界 **23:59** 兜底（`source=auto_checkout`），**唔係**關門時間；現況只有手動 Day-end + Generate 回填過去日，**無** 23:59 cron、**無** 00:00 `attendance_status` 重置（見 §5 #M14）。
- 月度彙總 = 每日 slots 加總 × 0.25。`locations.business_hours` 係結構化 JSON：`{"monday": {"open": "09:00", "close": "18:00"}, …, "saturday": null}`。
- Payroll：聚合當月 `attendance_summaries` 嘅 slots，按 `staff_profiles` 薪資率計 `base_salary`／`overtime_pay`／`holiday_pay`／`gross_pay`／`net_pay`；凍結 `hourly_rate_snapshot`／`ot_multiplier_snapshot` 防調薪影響歷史。`approved`／`paid` 記錄 Generate 會 skipped；`adjustment_1`／`adjustment_2` 係純手動調整、Generate 永不覆寫；`gross = base + OT + holiday + commission_pay + adj1`，`net = gross + adj2`。
- 分成：`staff_profiles.commission_rate`（0–100，`NULL`＝無）嘅員工按發票級 Tutor 匹配——`tutor_unit_id` 有值只按 id 匹配（員工改名唔受影響），無值先 fallback 舊式唔分大小寫名字匹配。正數發票按**收款月**計分成（posted receipt 嘅 `receipt_date` 落喺工資月，發票 bill month 無關）；已開或已付 credit note 按 bill month 扣減；結果寫入 `commission_pay`。`commission_pay` 只計 **HKD** 發票；非 HKD 發票按幣種另計（同一比例）寫入 `payroll_records.commission_other`（JSON 可空，`[{currency, base_total, amount, count}]`），**不入** gross／net，每次 Generate 重算，薪資詳情、Payroll Review、薪資單列印另列 `Commission (USD)` 等行。已有記錄用 `commission_rate_snapshot` 舊比例，要套用新比例需刪記錄再 Generate。發票未填 Tutor 唔計；搵唔到或同名唔唯一唔派發，詳情由 `commission_warnings` 回傳 + Web 提示；`GET /api/payroll-records/{id}/commission-detail` 返回分成明細（每行帶 `currency`，另有 `other_currencies` 按幣種分項）。分成員工當月無考勤，只要有合資格發票都會建記錄。

#### API（全部 Admin）

| Endpoint | 說明 |
| ------ | ------ |
| `GET /api/attendance-summaries` | 每日明細分頁（`unit_id`、`date_from`/`date_to`、`unit_type`、`is_complete`；`X-Total-Count`） |
| `GET /api/attendance-summaries/overview` | unit × 月份聚合（`date_from`、`date_to` 必填；`search` ILIKE code／名） |
| `POST /api/attendance-summaries/generate` | 從 `attendance_events` upsert `attendance_summaries`（鍵 `unit_id`+`summary_date`）；僅選中月份、唔篩 `unit_type`、寫 audit log；會刪當月已無 check-in 嘅彙總列，但保留 `calculation_method="seed"` |
| `GET /api/payroll-records` | 薪資分頁（`year`、`month` 必填；`status`：`draft`/`calculated`/`approved`/`paid`/`cancelled`） |
| `POST /api/payroll-records/generate` | 聚合當月彙總；回 `{created, updated, skipped, commission_warnings}` |

#### Web UI

- `/attendance/summaries` 主從式：工具列（月份箭頭、Type 篩選預設 **Staff**、Generate、Refresh）→ 統計卡（整月聚合）→ 總覽（每人一行月度彙總）→ 點列入每日明細（Regular / Reg slots / OT / OT slots + 狀態 chips）。Generate 成功提示喺 `src/utils/formatGenerateResult.ts`（區分首次／重算／無事件但有舊彙總／無事件無彙總）。
- `/attendance/payroll` 主從式：月度薪資總覽 → 點列入明細（直接讀該 unit 當月 `attendance_summaries`，同 Summaries 明細同一資料源）；可編輯 Adjustment 1/2 與 remark。分成員工喺 Unit 編輯表單 **Compensation** 區開 `Commission / sharing`（預設 70%）；明細頁有 **Commission** 區（已收發票連收條號碼／日期、credit notes、awaiting payment）。有分成嘅列印：第一頁係原本糧單（公司名同 PAYROLL SLIP 同一字級），第二頁先印佣金 summary；無分成只印第一頁。
- 狀態流程：`draft`／`calculated` → Approve → `approved` → Pay → `paid`。`admin` 可刪自己 Team 的薪資紀錄，`superadmin` 可刪任何 Team 的紀錄。

#### Seed 與常見問題

- `python seed.py`（或 `--summaries`）寫入 2026-05–07 測試彙總（`calculation_method="seed"`，**無**對應打卡事件）——所以瀏覽有資料但 Generate 顯示「No check-in events」屬正常；無事件時 Generate 會清 orphan 列但保留 seed 列。
- 常見疑問：未按 Generate 有資料 = seed 或之前 Generate 過（瀏覽只讀 DB）；`updated` 計數唔代表數值有變；Type 篩選只影響顯示，Generate 處理全部有打卡嘅 unit；Incomplete 只係「當天缺簽退且未到日界」；Auto checkout **唔算完整自動版**（見 §5 #M14）。

#### 相關檔案

`apps/api/app/services/summary_generator.py`、`overtime.py`、`payroll_generator.py`、`auto_checkout.py`；`routers/attendance_summaries.py`、`payroll_records.py`；`apps/web/src/pages/attendance/summaries.vue`、`payroll.vue`、`api/attendance/summaries.ts`、`payroll.ts`、`utils/formatGenerateResult.ts`。

### 1.14 Inventory 模組（2026-10-27 推翻原決定）

~~2026-09-04 曾拍板「ERP／庫存不在本 repo 做，是獨立新專案」（#F1）。~~ **2026-10-27 該決定被推翻**：Inventory 模組已在 `juku-attendance` 落地，由 runtime feature flag `INVENTORY_ENABLED`（API env，預設 `false`）把關。**2026-11-23 再關掉**：測試機同本地設 `INVENTORY_ENABLED=false`，CPA 側欄另外隱藏 `attendance-inventory`。模組暫時留住，之後會從這個 repo 移除（見 §5 #L13）。生產本來就關。「唔好把家具塞進 `course_skus`／`units`／`attendance_events`」嘅隔離原則仍然有效。

#### 模組範圍

| 模塊 | 內容 | 路由 |
| ------ | ------ | ------ |
| Stock core | categories、items（單圖）、stocks、movements、transfers、stocktakes、CSV | `/api/inventory/...` |
| Purchasing | suppliers、PO、GRN、purchase returns | `/api/inventory/...` |
| Sales | customers、sales orders（可出 proforma）、delivery orders | `/api/inventory/...` |
| Invoicing | inventory invoices、receipts、credit notes；**發出 invoice 時扣庫存**；DO 係 invoice 嘅子單；流程 SO → invoice → DO | `/api/inventory/...` |
| Reports / Dashboard / Alerts | 庫存報表、dashboard、低庫存提示 | `/api/inventory/...` |

#### 隔離規則（同學費／課程／打卡完全分開）

- 只有**新表**（`inventory_*`、`suppliers`、`purchase_orders*`、`goods_receipt*`、`purchase_return*`、`customers`、`sales_orders*`、`delivery_orders*`、`inventory_invoices*`、`inventory_receipts`、`inventory_credit_note*`），**冇改任何現有表**。
- 庫存單據同庫存數量嘅 FK 指 `inventory_warehouses`、`users`；`customers.student_unit_id` → `units`（SET NULL）。同打卡中心嘅唯一連接係 `inventory_warehouses.location_id`（可空，ON DELETE SET NULL）。
- 單據編號用自己嘅 `inventory_counters`（按倉庫），同 `invoice_counters`／`credit_note_counters` 分開。編號用倉庫 `code`（例如 `PO-MK-000001`）。
- 家具／貨品**仍然唔好**入 `course_skus`、學費 Generate、`attendance_events`。

#### Feature flag 行為

- `INVENTORY_ENABLED=false`（預設）：所有 `/api/inventory/*` 回 **404**；inventory alerts loop 唔會起（無通知）。
- `GET /api/features`（公開、免登入）回 `{"inventory": bool}`——web image 兩邊伺服器共用，所以**唔可以用 build-time VITE var**，係 runtime 問 API。
- Web：flag 關嗰陣側欄 Inventory 群組唔顯示；行入 `/attendance/inventory/*` 會被 router guard 導返 dashboard。
- Alerts 要 `INVENTORY_ENABLED` **同** `INVENTORY_ALERTS_ENABLED` 都係 true 先會跑。
- `AttendanceConfirmDialog`（全站共用）家陣喺標題左邊顯示 tone icon，行為不變；新 `GlobalConfirmDialog` 掛喺 App.vue（inventory 頁用）。
- Inventory UI 慣例：成功操作用 `useToast`（`AppToastStack` 全域掛喺 `App.vue`）；彈窗內出錯顯示喺彈窗內，頁面層級操作出錯用 error toast；金額一律 `formatMoney()`（`utils/inventoryDisplay.ts`）；彈窗闊度 560（簡單表單）／900（有行表），手機全螢幕；`GET /inventory/dashboard` 回 `overdue_days`。
- Stocktake apply 規則：按**差異**調整，新庫存 = 套用當刻即時庫存 +（`counted_qty` − 開單時 `system_qty`）；差異為 0 或未點數嘅行跳過。開單後至套用前發生嘅入／出貨唔會被點數覆蓋；調整後低於 reserved 或負數會 422（整張不套用）。
- 取消銷售單會一併刪除該單嘅 **draft** 發票（已發出嘅發票不受影響）；SO 已取消時 draft 發票不能 Issue（409）。
- 折讓單行金額會按行小計比例攤分發票整單折扣（尾差落在最後一行），所以有折扣嘅發票可以全數折讓；折讓總額仍不能超過發票未收餘額，已全數收款嘅發票要先作廢收據（UI 會停用 Create Credit Note）。
- 庫存移動列表 `date_from`／`date_to` 按香港日曆日計；items 列表搜尋（server 同 web）包含 `barcode`；銷售單列表 API 支援 `search`（so_no／buyer_name）。CSV import 只喺 CSV 有 `barcode`／`other_cost` 欄時先會更新對應欄位；`NaN`／`Infinity` 當錯誤行。
- GRN 日期更正：只有 **draft** 收貨單可改（`PATCH /goods-receipts/{id}`：`receipt_date`／`notes`／`lines`，非 draft 回 409）；Web 在詳情右上 ⋮ → Edit date & notes。已確認嘅要改日期就 Void 再重開。
- 庫存異動 effective date（Migration **055**）：`inventory_movements.effective_date`（DATE，可空，NULL＝同 `created_at` 日期）。只有 **GRN Confirm** 會寫入（＝`receipt_date`），GRN void 同其他來源一律 NULL。排序同 `balance_after` 仍然跟 `created_at`，**唔跟** effective date。`GET /movements` 同 `/reports/movements-summary`、`/reports/write-offs` 嘅 `date_from`／`date_to`：有 effective_date 就用佢，否則用 `created_at`（`services/inventory.py::movement_date_clause`）。Web 異動頁日期格如與 `created_at` 本地日期不同會顯示「Received DD/MM/YYYY」。Postgres 升級時會用 `goods_receipts.receipt_date` 回填舊 GRN 入庫異動。
- Item 欄位（Migration **051**）：`inventory_items` 加 `barcode`（String(100)，可空，有 index、非 unique；API trim 後空白存 NULL）同 `other_cost`（Numeric(10,2)，可空，≥0）。`cost_price` 欄名不變；Item dialog label 改「Purchase price」，Items 表頭「Cost」改「Purchase price」並加「Other cost」欄。Items CSV export／import 加 `barcode`、`other_cost` 兩欄；舊 CSV 冇呢兩欄照樣入到（update 時會清返 NULL，同 `cost_price` 一致）。

#### 倉庫同中心脫鉤（Migration 052）

庫存唔再直接用打卡中心 `locations`。新表 `inventory_warehouses`：`code` String(20) UNIQUE（派單號）、`name_zh` 必填、`name_en`／`address`／`phone` 可空、`location_id` 可空（FK `locations.id` ON DELETE SET NULL，表示掛喺邊個中心）、`is_active`。

`inventory_stocks`、`inventory_movements`、`inventory_stocktakes`、`inventory_counters`、`purchase_orders`、`goods_receipts`、`purchase_returns`、`sales_orders`、`delivery_orders`、`inventory_invoices`、`inventory_receipts`、`inventory_credit_notes` 嘅 `location_id` 改名 `warehouse_id`，FK 改指 `inventory_warehouses.id`，ondelete 沿用原本（counters 係 CASCADE，其餘 RESTRICT）。調撥冇獨立表，仍然係兩筆 movement。唯一約束同索引名同步：`uq_inventory_stocks_item_warehouse`、`uq_inventory_counters_wh_type`、`ix_inventory_movements_item_wh_created`。

升級時，每個已被上面任何欄引用嘅 location 會插一行倉庫，**id 沿用 location id**。code 用 `location.code`（空白就用 id 前 8 碼；長過 20 字截斷；截斷後撞碼就改用 id 前 8 碼）。名字、地址、電話、`is_active` 複製，`location_id` 指返原中心。因為 id 唔變，已有外鍵值同單號系列唔使改。未出現喺庫存資料嘅中心唔會自動變倉庫。

Downgrade 前會檢查每個 warehouse id 是否存在於 `locations`；有升級之後先新增、對唔上中心嘅倉庫就 raise，唔會靜靜刪資料。

API（AdminOnly，仍受 `INVENTORY_ENABLED` 把關）：

| 方法 | 路徑 | 說明 |
| ------ | ------ | ------ |
| GET | `/api/inventory/warehouses` | `?is_active`、`?search`（code／name_zh／name_en） |
| POST | `/api/inventory/warehouses` | 建立；code 重複 409；`location_id` 有給就要存在，否則 422 |
| PATCH | `/api/inventory/warehouses/{id}` | 更新，規則同上 |
| DELETE | `/api/inventory/warehouses/{id}` | 有庫存、流水或單據（含編號 counter）→ 409，應改為停用 |

列印 payload 用 `warehouse_name_zh`／`warehouse_name_en`／`warehouse_address`／`warehouse_phone`（顯示名係 name_en，冇就 name_zh）。Web 頁 `/attendance/inventory/warehouses`；庫存各頁選單改 Warehouse，冇倉庫時總覽空狀態連去倉庫頁。

#### SPU／SKU（Migration 053）

喺品項（SKU）上面加一層產品（SPU）：1 個 SPU 對 N 個 SKU。**SKU 仍然係 `inventory_items` 嘅真實 row**，庫存、流水、PO／SO／發票行等所有 FK 照舊指 `inventory_items.id`，冇改。之後 BOM 會引用 SKU id。

- 新表 `inventory_products`：`code` String(100) UNIQUE（有 index）、`name_zh` 必填、`name_en`／`unit_of_measure`／`image_url` 可空、`category_id`（FK `inventory_categories.id` RESTRICT，可空，有 index）、`options` JSON（形狀 `dict[str, list[str]]`，例 `{"尺寸":["S","M","L","XL"]}`）、`is_active`、`created_at`／`updated_at`。
- `inventory_items` 加 `product_id`（FK `inventory_products.id` RESTRICT，可空，有 index）同 `variant_attrs`（JSON，可空，形狀 `dict[str, str]`，例 `{"尺寸":"S"}`）。
- API 回應 `InventoryProductOut` 帶 `skus`（`InventoryItemOut` 陣列，按 `sku_code` 排序）同 `sku_count`，兩者**都係計出嚟，唔儲存**；列表用 `selectinload` 一次載入，冇 N+1。
- `options` 驗證：key trim 後 1–50 字、最多 5 個 key；每個 key 至少 1 個值、最多 50 個值，值 trim 後非空且同 key 內唔重複；各 key 值數量相乘（組合數）**最多 200**，超過 422（`Options produce N combinations; the maximum is 200`），Web 產品彈窗即時顯示組合數並停用 Save；空 dict 存 NULL。
- 無 DELETE，停用用 `is_active`（同 items／categories 一致）。`code` 重複 409；`category_id` 要存在，否則 422。
- PATCH `options`：如果移走嘅 key 或值仍然被該產品任何 SKU 嘅 `variant_attrs` 用緊 → **409**；新增 key／值可以（舊 SKU 就冇呢個 key）。
- `POST /products/{id}/generate-skus`（054 起頁面唔再用，API 保留；body：`sale_price`、`cost_price` 可空 ≥0，`reorder_level` ≥0 預設 0）：按 `options` 嘅 key 次序同值次序做笛卡兒積；已有相同 `variant_attrs` 嘅組合跳過（所以重複執行、加值後再執行都安全）。每個新 SKU：`sku_code = {product.code}-{值以 - 連接}`、`name_zh = {product.name_zh} {值以 / 連接}`（`name_en` 同樣，產品有先填）、複製產品嘅 `category_id`／`unit_of_measure`／`image_url`、寫 `variant_attrs`。已有 SKU 嘅 `variant_attrs`（非空）key 集同 `options` key 集不同（例如已有 SKU 之後先加咗新 option key）→ **409** `SKUs … are missing option(s) …`，要先喺 Item 編輯補返新 key 嘅值先可以產生（`variant_attrs` 為空／null 嘅手動掛靠 SKU 唔計）；Web 產生彈窗會預先警告並停用 Generate；產品冇 `options` → 422；產生嘅 code 超過 100 字 → 422；任何 code 已被其他品項用 → 409 並列出衝突 code，**全部唔建立**。永遠回 200 同最新 `InventoryProductOut`；一次 audit 記錄建立嘅 code。
- Items 建立／更新：`product_id` 要存在，否則 422；冇 `product_id` 就唔可以有 `variant_attrs`（422）；產品有 `options` 時 `variant_attrs` 嘅 key 要係 option key、值要喺該 key 嘅值內（422）；同一產品其他 SKU 已用相同 `variant_attrs` → 409。PATCH 將 `product_id` 設 null 會同時清走 `variant_attrs`。`GET /items` 加 `?product_id=`。
- Items CSV 匯入／匯出仍**未**支援產品欄位（`product_code`／`variant_attrs`，見 §5 #L8）；品牌同分類路徑見下面 054。
- 授權：所有新端點 AdminOnly，受 `INVENTORY_ENABLED` 把關。
- Web：見下面「貨品頁（054 改版）」。

#### 品牌、兩層分類、貨品一次過儲存（Migration 054）

- 新表 `inventory_brands`：`name_zh` 必填（trim 後唔分大小寫唔可重複，409）、`name_en`、`is_active`、timestamps。無 DELETE，停用用 `is_active`。`GET /brands?is_active=`、`POST /brands`、`PATCH /brands/{id}`。
- `inventory_categories.parent_id`（自我 FK，ON DELETE RESTRICT，可空，有 index）：最多兩層（分類 › 子分類）。建立／PATCH 規則：`parent_id` 要存在（422）且本身係頂層（422 `Only 2 levels allowed`）；自己唔可以做自己上層（422）；有子分類嘅分類唔可以掛上層（422）；同一上層下 `name_zh` trim 後唔分大小寫唔可重複（409，頂層之間亦然）。`InventoryCategoryOut` 帶 `parent_id`。
- `inventory_products.brand_id`、`inventory_items.brand_id`：FK `inventory_brands.id` RESTRICT，可空，有 index；`brand_id` 要存在，否則 422。品牌同分類互相獨立，分類可以揀頂層或子分類。
- 篩選：`GET /items`、`GET /products` 加 `?brand_id=`；`?category_id=` 會包含該分類嘅子分類。
- **產品 + 規格一次過儲存**：`POST /products`、`PATCH /products/{id}` 的 body 可帶 `skus`（`InventoryProductSkuInput`：`id`、`sku_code`、`variant_attrs`（必填，非空）、`sale_price`、`cost_price`、`other_cost`（≥0）、`barcode`、`reorder_level`（預設 0）、`is_active`（預設 true））。整個請求喺同一個 transaction，任何驗證失敗就 rollback，乜都唔寫入。
  - POST：`skus` 入面唔可以有 `id`（422）；有 `skus` 就一定要有 `options`（422）。
  - PATCH：有 `id` ＝更新該 SKU（`id` 必須屬於呢個產品，否則 422）；冇 `id` ＝新增。**冇列出嘅 SKU 保持不變，永不刪除**（有庫存歷史）。
  - 套用後驗證：每個有 `variant_attrs` 嘅 SKU 嘅 key 集要同 `options` key 集完全一致、值要喺 `options` 內（422 並指出 SKU）；兩個 SKU 唔可以有相同 attrs（409）；`sku_code` 喺請求內同 DB 內唔可重複（409 並列出）。所以**加新規格 key 要喺同一次 PATCH 用 `id` 行為所有現有 SKU 補值**，否則 422，唔會留下「做咗一半」嘅狀態。冇帶 `skus` 嘅 PATCH 維持舊行為（移走仍被使用嘅 option 值 409）。Options 組合數 ≤ 200 規則不變。
  - SKU `name_zh`／`name_en` 一律由產品名＋規格值（以 ` / ` 連接）計出，client 傳嘅名稱唔採用；冇 attrs 嘅 SKU 只用產品名。產品 PATCH 改咗名稱、分類、品牌或單位，會同步到**所有** SKU（名稱用各自 attrs 重新計）；新 SKU 建立時複製產品 `image_url`，之後改產品圖唔會同步。
  - 一次請求一條 audit 記錄，列出建立同更新嘅 SKU code。
  - **停用不變式**：產品 `is_active=false` ⇒ 其所有 SKU 一律 `is_active=false`（POST／PATCH 套用完 `skus` 後強制，無視 payload；audit 記錄 `deactivated_skus`）。重新啟用產品唔會自動啟用 SKU，由 payload 各行決定。`POST／PATCH /items` 將屬於停用產品嘅 SKU 設為 `is_active=true` → **409** `Product is inactive`。
- `InventoryItemOut` 加 `brand_id`、`on_hand`（所有倉庫 `inventory_stocks.quantity` 總和，冇庫存為 0）。`on_hand` 只喺 `/items`、`/items/{id}`、items POST／PATCH、`/products*` 嘅內嵌 `skus` 填值（分組一次查詢，冇 N+1），其他回傳 item 嘅端點預設 0。
- Items CSV：匯出加 `brand` 欄（品牌 `name_zh`），`category` 欄子分類輸出 `上層 > 子分類`。匯入：`category` 接受路徑或單一名稱（單一名稱符合多個分類 → 該行報錯，要用路徑；找唔到仍然自動建立，路徑會連上層一齊建立）；`brand` 欄有值但搵唔到品牌 → 報錯（唔會自動建立品牌，整個匯入 422 不寫入）；冇 `brand` 欄嘅舊 CSV 唔會改動品牌。
- 貨品頁（054 改版）：`/attendance/inventory/items` 一行一件貨（單品或多規格貨品，可展開規格），篩選（搜尋／品牌／分類含子分類／顯示已停用），欄位：貨品、品牌、分類路徑、售價（多規格顯示範圍）、庫存（有規格庫存 ≤ 安全庫存且安全庫存 > 0 時警示）、狀態。新增／編輯用單一「貨品」彈窗（名稱、編號、品牌、分類、單位、圖片；「此貨品有多個規格」開關：關＝單品價錢欄位；開＝規格編輯器＋各規格表格，儲存時 POST／PATCH `/products` 帶 `skus`）。已存在嘅單品唔可以轉做多規格（見 §5 #L10），多規格貨品亦唔可以改返單品；已被 SKU 使用嘅選項值唔可移除。分類同品牌管理喺 `/attendance/inventory/categories`（側欄 Inventory → Stock → Categories & Brands），貨品彈窗內可以用 ＋ 即時新增。
- 貨品彈窗嘅規格名稱／選項建議純前端：由現有產品 `options` 推算（名稱唔分大小寫合併，選項按首次出現次序合併），冇新表、冇新 API。
- Start Here 頁（`/attendance/inventory/workflow`）已包含貨品與規格說明、維護貨品步驟同 FAQ，中英並列；說明圖為 `apps/web/public/inventory-variants.svg`，總流程圖 `inventory-workflow.svg` 頂部有「0. Item setup」。
- Demo 資料：`apps/api/seed_inventory.py --catalog`（只可對 DB `attendance_inventory` 執行，經 API :8010、以 `demo_admin` 登入）只種品牌、兩層分類、8 個多規格貨品同 5 個單品，連期初庫存；已有 `DEMO-TSHIRT` 就跳過。`--reset-demo` 會一併清走（SKU → 產品 → 品牌 → 子分類 → 頂層分類；仍被非 demo 資料使用嘅會保留）。
- **名稱規則**：倉庫、品牌、分類、貨品、產品、供應商、客戶嘅 `name_zh`／`name_en` 至少填一個；`name_zh` 空白時由 `name_en` 填入（schema `fill_name_zh`，冇 migration，DB `name_zh` 仍然 NOT NULL）。更新時 `name_zh` 傳空字串用同一 payload 嘅 `name_en`，兩者皆空 422。Items CSV 匯入亦適用。品牌／分類唯一性檢查用填好之後嘅 `name_zh`。

### 1.15 品牌（Per-server Brand）

同一個 web image 可以按伺服器顯示唔同品牌。API env `APP_BRAND`（預設 `aqua`）經公開端點 `GET /api/branding` → `{"brand": "<key>"}` 話俾 web 知用邊個品牌（登入頁未登入都要讀，所以無 auth）。Web 端 `src/composables/useBranding.ts` fetch 一次（失敗／未知 key 一律落返 `aqua`），品牌定義喺 `src/config/brands.ts` registry：`title`（分頁標題／navbar）、`loginTitle`（登入頁）、`footerName`、`logo`、`primaryColor`（可選，覆寫 Vuetify `primary`，aqua／light／dark 全部 theme 一齊改）、`hiddenRoutes`（route name 前綴，側欄 `filterNavByFeatures` 過濾＋router guard 導去 `attendance-dashboard`；cpa 隱藏 `attendance-units`，側欄改為 Client Management `/attendance/clients` 同 Staff Management `/attendance/staff`，aqua 隱藏呢兩個新頁）、`terms`（label 覆寫，cpa 亦把 Student／學生顯示成 Client；`nav:<原標題>` 改側欄項目名；cpa 把 Courses／Course 顯示成 Services／Service，Class／Classes 顯示成 Line item／Line items；新增服務彈窗 Subject／Chinese name／English name 顯示成 Group／Name／Sub-name；新增 line item 彈窗 Chinese name／English name／Campus／Teacher / staff 顯示成 Name／Sub-name／Team／staff；名冊標題顯示成 Recurring Service；Join a student／Student／Find student 顯示成 Enrollment／Client／Find Client；名冊狀態顯示成 Active／Inactive。發票頁標題顯示成 Invoices，帳單表 Student 顯示成 Client，Location 選擇顯示成 Team，All locations 顯示成 All Teams；帳單表 Tutor 顯示成 Staff。手動發票 Student name／Tutor／Location (logo) 顯示成 Client／Staff／Team，Month／Bill month 顯示成 Period，Add a class 顯示成 Add Item；行價錢可以是 0。收據頁同新增收據 Location／Student／All locations／Month 顯示成 Team／Client／All Teams／Period；地點管理頁同側欄顯示成 Team Management）、`manualInvoiceDefaultLines`／`manualInvoiceMaxLines`（手動發票開單行數同上限）、`invoicePrintTemplate`（`aqua` 現有學費發票，或 `debit-note` DRJ 借項通知單）。地點編輯 Contact 分頁：cpa 的 Contact Person 係 5 行文字框（`locations.contact_person` 仍然 `String(255)`），aqua 仍然係單行。`aqua` 係生產外觀，用字同版面嘅覆寫對 aqua 係 no-op；標誌係盈達。CPA 和 CCTH 設 `APP_BRAND=cpa`（用字仍然係 placeholder）。補習社（`aqua`）側欄、登入頁、載入畫面同瀏覽器圖示用盈達標誌（`apps/web/public/brands/yingda-logo.png`）。CPA 側欄同登入頁仍然用 E 標誌（`apps/web/src/assets/images/logos/aqua-logo.png`）。預設分頁圖示 `favicon.ico` 是 E。`GET /api/branding` 返回 `aqua` 後，載入畫面和分頁圖示換成盈達；返回 `cpa` 時維持 E。手機 app 的 icon、splash 同登入標誌跟 `EXPO_PUBLIC_APP_VARIANT`：`aqua` 用盈達（`apps/mobile/assets/logo-aqua.png`），`cpa` 用 E（`apps/mobile/assets/logo.png`）。`index.html` 嘅 pre-JS 分頁標題仍然係 AQUA Attendance，品牌標題要 JS 跑咗先生效。

### 1.16 Job Management（CPA 工時）

CPA 核數工時與專案資源紀錄，取代老闆提供的 Excel `CCTH_AFRC_Daily_Timesheet_Template.xlsx`（AFRC 巡查及 HKSQM 1／2）。給 CPA 和 CCTH 用。Excel 範本及 CCTH HR 名單放在開發者本機 `C:\Users\Kendrick\Desktop\CCTH Excel`，HR 名單含個人資料，不放進 git。

**開關**：API env `JOB_MANAGEMENT_ENABLED`（預設 `false`），`GET /api/features` 回 `job_management`。Web `useFeatureFlags().featureFlags.jobManagement` 為 `false` 時，側欄不顯示 Job Management 群組，進入 `/attendance/job-management/*` 會被 router guard 導回 dashboard。品牌 `aqua` 的 `hiddenRoutes` 亦包含 `attendance-job-management`，所以補習社即使誤開也看不到。

**已做**

- Guide（`/attendance/job-management/guide`）：靜態說明頁，所有登入角色可開，分成三個分頁。What to do 保留六步操作及 WY258-AA25 例子。Regulatory purpose 跟 Excel `1_AFRC_Policy_Guide` 第 1 節原文，包括欄名、標準名稱及英文句子。How to record 是按職級記錄，加上 Excel 第 3 節六步使用說明（每步附畫面示意）。中英並列，英文為主。
- Lists（`/attendance/job-management/lists`，Admin；側欄用 CASL subject `JobAdmin`，`user` 角色看不到）：7 個分頁，全公司共用，存在 `job_list_items`（§10.4）。API 第一次讀而表是空時寫入 Excel 第 6 張及第 5 張非收費代號的預設值（`app/services/job_lists.py`），所以新 DB、測試、正式機都一樣。內置項目（有 `system_key`）：角色 7 個、類別 6 個（兩個收費）、階段 7 個、人事狀態 3 個、活動 13 個（NC-CPD、NC-SOQM、NC-ADMIN、NC-BD、LV-AL、LV-OTL、LV-SL、LV-STUDY、LV-EXAM、LV-BL、LV-NPL、LV-PH、LV-TYPHOON）；只可改名、改次序、改活動代號，不可刪、停用、改收費或搬類別。職級及工作地點沒有內置項，可自由增刪。職級有「Manages team」開關（068 `can_supervise`；預設 Partner、EQCR、Audit Director、Senior Audit Manager、Audit Manager 開）：該職級的員工登入後可看及代填自己登記 Team 員工的工時、All Timesheets 及 Summary Dashboard，但不會因此有 Admin 權限，亦不能 Approve 不是交給自己的行。活動必須有代號（自動轉大寫）及所屬類別。刪除只建議用在未被使用的項目；有員工用的職級刪除回 409（改為停用）；之後工時頁引用後其他清單亦會擋刪除。HR 狀態只用內置的三個，畫面不提供新增。頁頂 Firm name（`job_settings`）用於列印聲明，只有 superadmin 可改。
- 員工連結（064）：`users.staff_unit_id` 一個登入帳號對一位 Staff（唯一），在 Users 頁「Linked staff」選；只可連自己 Team 的 Staff，已被其他帳號連上回 409。Staff 表單加 Firm Grade（Lists 的職級，下面提示能否管理 Team）、Primary Approver（可多位、可跨 Team，不可是自己；新加的人必須在職）及 Must submit a weekly timesheet（`requires_timesheet`，預設開）。審批人存在 `staff_approvers`，`default_approver_id` 保留第一位。Staff Management 多一欄 Login account，User Management 多一欄 Linked staff，兩頁各有一句說明；Staff 表單和列表用 Staff、Team 字眼。以上欄位只在 CPA 而且 `jobManagement` 開時顯示；現有 Position 不變。User Management 的 Login access enabled 關掉後，辦公室登入停止；已連結的員工仍可用 PIN 填工時。審批人要審批，仍須開著辦公室登入。
- Jobs（`/attendance/job-management/jobs`，065）：畫面照 Client Management（標題、Refresh／Add Engagement、搜尋＋Team＋Status 篩選、表格、分頁、900px 表單）。欄位：Team、Client（`unit_type = student`）、Engagement / Activity ID（同 Team 內不分大小寫唯一，409）、Engagement Type & Period、Entity Category（PIE／Non-PIE）、HKEX Stock Code、FYE（文字，如 31-Dec）、Engagement Partner／EQR／Engagement Manager（Staff，可空，可跨 Team）、Budgeted Hours、Audit Report Date、Status（Active／Closed）、Notes。選 Client 時，Entity Category 及 HKEX Stock Code 從該 Client 抄下（067，存在 `student_profiles.entity_category`／`stock_code`），這個專案仍可改，例如附屬公司。Client 表單在 Job Management 開啟時同時顯示這兩欄和 School & guardian。Archive by = 報告日 + 60 日，API 計算不儲存；已過期而 Job 仍 Active 時紅字。辦公室帳號可看自己 Team 的 Job，新增／修改／刪除限 Admin。有 Job 的 Client 及 Team 不可刪除（409）。工時表單及 Staff 的 Firm Grade 可搜尋 Reference Lists，Admin 可在表單裡直接新增項目，不必先去 Lists。
- My Timesheet（`/attendance/job-management/my-timesheet`，066，側欄名 Daily Timesheet）：頁頂選 Staff / Partner Name（顯示「姓名 · 編號」），員工編號、Firm Grade、Primary Approver 及標準工時從 Staff Management 自動帶出，唯讀；只有 Admin 在 Staff Management 改職級及審批人。一般員工只有自己；Admin 及管 Team 職級可選自己 Team 的員工代填（API 帶 `staff_unit_id`），頁面顯示代填提示，新增的行記 `entered_by_user_id`，各頁顯示 Entered by、Edited by、Submitted by。代填只作紀錄，不擋審批。表格有 Approver 及 HR Review 欄；其他週有 Queried 行時頁頂提示並可跳過去。姓名顯示為「全名 (英文名)」。沒有連 Staff 而又不能看 Team 的帳號顯示提示。按週顯示，另有 This week／Last week 快捷（星期一開始），頂部 6 張卡：總時數、收費、PIE、OT、使用率、警示數。每行存在 `timesheet_entries`：日期、類別、Job 或活動、角色、階段、工作地點、正常及 OT 時數（0.1 小時）、工作內容，另抄下存檔時的審計職級。收費類別必須選自己 Team 的 Active Job、角色及階段（不可 N/A）及工作內容，活動清空；非收費類別必須選屬於該類別的活動，Job 清空。每行合計大於 0 且不超過 24。Draft 及 Queried 可改可刪；Submit week 一次提交該週所有 Draft／Queried 行，提交時按規則定審批人並清除上次的審批及 HR 結果；`first_submitted_at` 保留。
- Approvals（`/attendance/job-management/review`，側欄名 Approvals）：審批人在提交時決定並寫入 `timesheet_entry_approvers`（`services/timesheets.py` `pick_approvers`）：角色 assistant／senior／specialist → 該 Job 經理；manager → 該 Job 負責合夥人；其他（合夥人、EQR、非收費）或該人不能審 → 本人全部 Primary Approver。本人、已停用或沒有有效登入的人略過；一個都沒有時留空，由 Admin 處理。多位審批人任何一位批准即可。之後改審批人不影響已提交的行。同時處理同一行時只有先到的生效（`claim`），後到的收 409，畫面重新載入。Approvals 對 Admin 預設列出自己 Team 的全部行（My teams），可改看審批人是自己的行（Assigned to me），不用手填審批人。可按 Team 和 Staff 篩選。Admin 的 My teams 包括找不到審批人的行。沒有連 Staff 的 Admin 不會被送去 Assigned to me。表格欄位同 All Timesheets（Status 加 Excel 22 欄），最前多一欄勾選。HR / Admin Verified 欄只讀。每頁 100 行。有狀態（包括 All statuses）及日期篩選；勾選後 Approve（備註可空）或 Query（必須寫備註，員工在 Daily Timesheet 看到並可修改後再提交）。Status 選 Approved 時可 Reopen（必須寫原因）：行變 Queried 退回員工，清除 HR 覆核。
- HR Review（`/attendance/job-management/hr-review`）：只限 `users.is_hr_reviewer` 及 superadmin，開關只由 superadmin 在 User Management 設定，Admin 不能修改 HR reviewer 帳號。HR 在 Job Management 報表看全公司，其他頁面及代填範圍不變。每人每週一行，預設上週，可看最多 12 週，按 Team、Staff、狀態篩選。狀態依次為 Not submitted、Ready for HR、Returned to staff、Awaiting approval、Verified。Not submitted 只列在職、`requires_timesheet` 開、在職期間內且已開始的週。只覆核 Approved 行；批次 Verify 會顯示剩下未覆核的行數。Query 必須寫原因，行變 Queried，員工修改後重新審批。Undo 把 Verified 改回 Pending。記錄覆核人及時間。預設不能覆核自己，`hr_can_review_own` 可按帳號開放，歷史標 Self-review。
- 歷史（`timesheet_events`）：記錄新增、修改（前後值）、刪除、提交、再提交、批准、退回、重開及 HR 覆核。每行有歷史按鈕；Daily Timesheet 的 Week history 包括已刪除的行。操作人姓名另存，刪帳號後仍在。071 之前的操作沒有歷史。畫面日期時間一律香港時間。
- All Timesheets（`/attendance/job-management/all-lines`）：只是報表，沒有 Approve／Query／HR 操作。HR 看全公司，Admin 及管 Team 職級看自己 Team 加交給自己的行，其他審批人看自己的行加交給自己的行，其餘顯示提示。每頁 100 行，合計及 Export Excel 涵蓋全部符合的行。提交日是第一次提交日。篩選：狀態（預設全部）、Team、Staff、AFRC Compliance Check、期間（預設本月）。8 張卡：EP、EQR、Manager、Senior & Staff 時數、Leadership %、OT、PIE、警示行數。表格第一欄是 Status，其後照 Excel 多角色紀錄的 22 欄（姓名、職級、日期、星期、類別、Job／活動、Client Code、公司名、PIE、Engagement、角色、階段、工作內容、工作地點、正常／OT／合計時數、提交日、Approved By、批核日、HR / Admin Verified、合規檢查）。Approved By 已批時顯示批核人，未批時顯示審批人並註 pending。Superadmin 每行有 Delete，確認後刪除該行，歷史仍在。
- Dashboard（`/attendance/job-management/dashboard`，側欄名 Summary Dashboard）：篩選期間（預設本月，有日期快捷）、Team（Admin 及 HR）、Staff（可看報表的人）、Job，及是否包括 Draft（預設不包括）。Team 按員工的登記 Team 篩選，所以非收費行亦計入。頂部 6 張卡同 My Timesheet。之後照 Excel Summary Dashboard：A 類別（正常、OT、合計、佔比、行數，連 TOTAL）；B OT／OTL／淨 OT、CPD（活動 `nc_cpd`，目標每年 20 小時）、年假（`lv_al`）、進修考試假（`lv_study`／`lv_exam`）、病假及其他假（`lv_sl`／`lv_bl`／`lv_npl`）；C 審計階段 PIE／Non-PIE，收費行；D 角色 PIE／Non-PIE 及 Leadership ratio（EP + EQR + Manager ÷ 合計）；E 每個 Job 的預算、期間時數、期間 OT、To date、Budget Used %（超過 100% 紅字）及各階段時數。By staff：總時數、收費、使用率、OT、OTL taken（活動 `lv_otl`）、OTL balance（期間 OT 減 OTL taken）、Training（類別 `nc_cpd`）、警示數；補假及培訓只按人計。E 的 To date 及 Budget Used % 用該 Job 所有行，不受期間及員工篩選。另列最多 200 行有警示的行（Status 第一欄）。範圍同 All Timesheets，其他帳號只看自己。Print / PDF 印出畫面上的表格，最後加 Excel F 部分聲明及四個簽署欄。
- 合規檢查（Daily Timesheet、Approvals、All Timesheets、Summary Dashboard 及 Export Excel 都顯示，API 計算不儲存）：過了歸檔截止日、EQR 在報告日後、報告日後非第 6 階段、第一次提交（香港日期）比工作日遲超過 10 日或超過 10 日仍未提交、當日正常工時合計超過 8 小時。所有問題一次列出，只作提示，不擋提交。有警示時顯示警示。沒有警示時，Status 是 Approved 而且 HR 是 Verified 才顯示 Pass，否則顯示 Pending。缺 Job、角色、階段、工作內容或 0 小時在存檔時已擋。
- 角色與職級篩選（選項來自 `composables/useJobFilterOptions.ts`，已停用的項目排在後面）：Approvals、All Timesheets（含匯出）及 Summary Dashboard 用 `role_id` 和 `audit_grade_id`。`role_id` 選內置 N/A 時包括沒有角色的行；`audit_grade_id` 比對該行存檔時的職級。Summary Dashboard 的 Firm Grade 只給可看他人資料的人，列印會註明篩選。HR Review 及 Staff Management 的 `audit_grade_id` 比對員工目前的職級。User Management 可按 `role`（superadmin）、`is_hr_reviewer`、辦公室登入（`is_active`）和 Team（`location_id`）篩選；搜尋包括 username、全名和 email。列表顯示 Team。Staff Management 搜尋包括 Employee ID，並可篩選未設 Employee ID、未設 PIN、沒有登入帳號、辦公室登入已關。Client Management 可按 Entity Category 篩選，列表不顯示 Employment。Engagement Master 可按 Client 和 Entity Category 篩選。Primary Approver 選單頂部可按 Team 及 Firm Grade 篩選，關閉選單即清除。
- 員工頁（`/staff/shifts?view=guide|timesheet|dashboard`）：用 PIN 登入後內嵌 Policy Guide、Daily Timesheet 和 Summary Dashboard。`app/deps.py` 的 `get_timesheet_actor` 取已連結的帳號，即使該帳號 `is_active` 為 false 仍可用；在該次請求內降為 `user` 並關閉 HR 及管 Team 權限，所以即使 superadmin 也只看到自己的工時。Job 範圍是員工的登記 Team。歷史記在連結帳號名下。Web 在這頁只用 `staffShiftToken` 呼叫工時 API，不帶 cookie，401 時回到員工登入，不影響同一瀏覽器的辦公室登入。未連結帳號顯示提示。審批、HR 覆核及代填只在辦公室登入提供。

**資料關係**：Client（沿用 Client Management）→ Job（屬於一位 Client 及一個 Team）→ 工時（一位 Staff 在某日為某 Job 或非收費活動記的時數）。登入帳號 `users` 可連一位 Staff（一對一），連了才可以填工時及審批。

**側欄次序**（Job Management 放在 Staff Management 下面）

1. Policy Guide。
2. Reference Lists（Admin）。
3. Engagement Master。
4. Daily Timesheet。
5. Approvals（審批人是自己的行；Admin 可切換看自己 Team）。
6. HR Review（HR reviewer 及 superadmin）。
7. All Timesheets（報表，Admin、HR、管 Team 職級及審批人）。
8. Summary Dashboard。

下一階段見 §5 #M32。

**與 Excel 的差別**：Excel 原本漏了「收費行沒有 Job」及「未提交逾期」，系統已補上（見上面合規檢查）；Excel 第 9 行多出的日期（2026-12-14）不跟。

---

## 2. 本地開發與快速開始

### 2.1 推薦開發模式（Hybrid）

PostgreSQL 跑在 Docker；API 與 Web 在本地機器（hot reload）。

| Terminal | 目錄 | 指令 | 時機 |
| ---------- | ------ | ------ | ------ |
| 1 | repo root | `docker compose up -d db` | 重開機後或 DB 未執行時 |
| 2 | `apps/api` | `python -m uvicorn app.main:app --reload` | 每次開發 |
| 3 | `apps/web` | `npm run dev` | 每次開發 |

關閉 Terminal 2–3 只會停止 API/Web。DB container 持續運行直到 `docker compose down`。資料透過 Docker volume 持久化。

**網址**：API <http://localhost:8000/docs> · Web <http://localhost:5173/attendance/login>

### 2.2 首次設定 — 完整堆疊

```bash
# 1. DB + API
docker compose up -d db
cd apps/api
cp .env.example .env
pip install -r requirements.txt
python -m alembic upgrade head
python seed.py
python -m uvicorn app.main:app --reload

# 2. Web
cd apps/web
cp .env.example .env
npm install
npm run dev
# Open: http://localhost:5173/attendance/login

# 3. Mobile
cd apps/mobile
cp .env.example .env
# 編輯 EXPO_PUBLIC_API_URL 為 LAN IP（實體裝置）
npm install
npx expo start
```

### 2.3 常用指令

| 任務 | 指令 |
| ------ | ------ |
| 跑 migration | `python -m alembic upgrade head`（從 `apps/api`；PATH 上通常沒有裸 `alembic`） |
| 重載種子資料 | `python seed.py` |
| 安裝新依賴 | `npm install` / `pip install -r requirements.txt` |
| 檢視 DB | DBeaver 連線 `127.0.0.1:5432`；帳密見 `apps/api/.env.example`（本地開發預設） |

### 2.4 測試

```bash
cd apps/api
pip install -r requirements.txt   # 含 aiosqlite
pytest -v
pytest tests/test_auth.py -v
pytest tests/test_scan.py -v
```

---

## 3. 生產部署

### 3.1 架構

單一伺服器運行四個服務：

- **web** — Vue admin（nginx）from GHCR
- **api** — FastAPI from GHCR
- **db** — PostgreSQL 16
- **caddy** — HTTPS reverse proxy

Mobile App 獨立編譯；指向 `https://<API_DOMAIN>/api`。

### 3.2 前置需求

- Ubuntu 伺服器 + 公開 IP
- DNS A 記錄：`app.yourdomain.com` 與 `api.yourdomain.com` 指向伺服器 IP
- GitHub Actions 已發布 image 到 GHCR（`docker-publish` workflow on `main`）

### 3.3 安裝 Docker

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y ca-certificates curl gnupg lsb-release
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable docker
sudo systemctl start docker
```

免 sudo 執行 Docker（選用）：
```bash
sudo usermod -aG docker $USER
newgrp docker
```

### 3.4 登入 GHCR

建立 GitHub Personal Access Token（`read:packages` 權限）：

```bash
echo "YOUR_GITHUB_PAT" | docker login ghcr.io -u YOUR_GITHUB_USERNAME --password-stdin
```

### 3.5 準備 deploy 目錄

```bash
mkdir -p ~/aqua-attendance/deploy
cd ~/aqua-attendance/deploy
```

從 repo 複製以下檔案到伺服器：

- `docker-compose.prod.yml`
- `Caddyfile`
- `.env.example` → `.env`
- `first-boot.sh`, `update.sh`, `reset-db.sh`

```bash
cp .env.example .env
chmod +x first-boot.sh update.sh reset-db.sh
```

### 3.6 生成 API 密鑰

API container 以 `ENV=production` 運行。啟動時**若密鑰仍是佔位符或短於 32 字元會直接拒絕啟動**。

```bash
openssl rand -hex 32   # 執行兩次，分別用於 SECRET_KEY 與 QR_SECRET
```

填入 `deploy/.env`：
```env
SECRET_KEY=<第一次的 64 字元 hex>
QR_SECRET=<第二次的 64 字元 hex>
```

規則：
- 兩個值**必須不同**（用途不同）
- **不要** commit 真實密鑰到 Git
- 上線後輪替密鑰會使既有登入與 QR 失效；規劃維護時段

Windows 無 OpenSSL：使用 WSL/Git Bash，或 PowerShell：
```powershell
[Convert]::ToHexString((1..32 | ForEach-Object { Get-Random -Maximum 256 })).ToLower()
```

### 3.7 編輯 deploy/.env

| 變數 | 設定值 |
| ------ | -------- |
| `APP_DOMAIN` | App 主機名 |
| `API_DOMAIN` | API 主機名 |
| `WEB_IMAGE` / `API_IMAGE` | `ghcr.io/<user>/aqua-attendance/web:main` 等 |
| `POSTGRES_PASSWORD` | 強密碼 |
| `SECRET_KEY` / `QR_SECRET` | 兩組 `openssl rand -hex 32` |
| `CORS_ORIGINS` | `https://app.yourdomain.com` |
| `INVENTORY_ENABLED` | （可選，預設 `false`）Inventory 已在測試機同本地關掉，之後會移除（§5 #L13）。生產維持唔設 |
| `JOB_MANAGEMENT_ENABLED` | （可選，預設 `false`）CPA 和 CCTH 設 `true`。手工複製的 compose 要先在 `api.environment` 加 `JOB_MANAGEMENT_ENABLED: ${JOB_MANAGEMENT_ENABLED:-false}`（§1.16） |
| `OFFICE_SCAN_BILLING_ENABLED` | （可選，預設 `true`）CCTH 設 `false`。手工複製的 compose 要先在 `api.environment` 加 `OFFICE_SCAN_BILLING_ENABLED: ${OFFICE_SCAN_BILLING_ENABLED:-true}` |

API 會把上傳圖片寫進 Docker volume `uploads`（container 內 `/data/uploads`）。重新套用 `docker-compose.prod.yml` 後才會掛上；未掛 volume 則下次佈署圖會消失。

> ⚠️ **出勤三台都是手工複製**（`~/aqua-attendance/deploy`）：CPA `Ubuntu-Aqua-Attendance-Demo`（`35.73.36.116`）、CCTH `ccth-erp`（`18.177.165.166`）、補習社 `Ubuntu-Aqua-Attendance`（`57.180.114.85`）。`update.sh` 只 pull 本 repo 的 `:main` image，不會更新 compose。`Ubuntu-testing-deploy` 已改拉 `aqua-erp-suite` image，不再部署本 repo。`INVENTORY_ENABLED` 預設 `false`。CCTH 是 CPA 品牌，`APP_BRAND=cpa`，`JOB_MANAGEMENT_ENABLED=true`，資料庫與 CPA 分開。部署順序：CPA → CCTH → 補習社。驗證：`curl -s http://localhost/api/features`。

**僅用 IP（無域名）**：`APP_DOMAIN` 與 `API_DOMAIN` 都設為公開 IP。Caddy 會將 `/api/*` 導到 API，其餘導到 Web。

若 API container 啟動後立即退出，檢查 log（通常是佔位符密鑰）：
```bash
docker compose -f docker-compose.prod.yml --env-file .env logs api --tail=30
```

### 3.8 Web Image 必須包含 API URL

GitHub → **Settings → Secrets and variables → Actions → Variables**：
- `VITE_ATTENDANCE_API_URL` = `https://api.yourdomain.com/api`

修改後需重新執行 **Publish container images** workflow，web bundle 才會使用正確的 API URL。

### 3.9 啟動服務

使用腳本：
```bash
./first-boot.sh    # 首次：檢查 Docker、pull image、up -d
```

或手動：
```bash
docker compose -f docker-compose.prod.yml --env-file .env pull
docker compose -f docker-compose.prod.yml --env-file .env up -d
docker compose -f docker-compose.prod.yml --env-file .env ps
```

#### 種子資料庫（首次安裝）

`first-boot.sh` **不會** 執行 `seed.py`。container 健康後：
```bash
docker compose -f docker-compose.prod.yml --env-file .env exec api python seed.py
```

產生 `admin` / `superadmin` 與範例 units。只要兩個登入帳號時用 `python seed.py --users-only`。**立即修改密碼**。

若要全新開始（migration + seed），使用 `reset-db.sh`（破壞性）。

### 3.10 驗證

- App: `https://app.yourdomain.com/attendance/login`
- API health: `https://api.yourdomain.com/api/health`
- Swagger: `https://api.yourdomain.com/docs`

### 3.11 更新到新版本

CI 推送新 image 後：
```bash
cd ~/aqua-attendance/deploy
./update.sh
```

或：
```bash
docker compose -f docker-compose.prod.yml --env-file .env pull
docker compose -f docker-compose.prod.yml --env-file .env up -d
```

### 3.12 重置資料庫（breaking schema change）

```bash
cd deploy
./reset-db.sh
```

流程：停 API → DROP + recreate schema → pull latest image → 啟動 API（自動跑 migration）→ 執行 `seed.py` → 重啟所有服務。

> ⚠️ **警告**：刪除**所有**資料。僅用於 breaking upgrade 或全新安裝。

### 3.13 輔助腳本

| 腳本 | 用途 |
| ------ | ------ |
| `first-boot.sh` | 檢查 Docker、pull image、up -d |
| `update.sh` | Pull 最新 image 並重啟 |
| `reset-db.sh` | 清空 DB、migration、seed |

### 3.14 上線前安全檢查清單

- [ ] `SECRET_KEY` 與 `QR_SECRET` 已透過 `openssl rand -hex 32` 設定（API 會在 `ENV=production` 時強制驗證）
- [ ] `POSTGRES_PASSWORD` 為強密碼
- [ ] `seed.py` 後修改種子帳號密碼
- [x] 公開 `POST /api/auth/register` 已停用（403）
- [ ] Caddy HTTPS 已配置真實域名
- [ ] `CORS_ORIGINS` 僅包含 app URL

---

## 4. CI/CD 說明

### 4.1 整體流程

```
[你的筆電] → [GitHub] → [GHCR Registry] → [雲端伺服器] → [使用者]
   寫 code     測試 &      儲存 image      執行 image       使用 app
              編譯
```

| 階段 | 功能 | 工具 |
| ------ | ------ | ------ |
| 1. Code | 開發功能 | Cursor / VS Code |
| 2. CI | 自動測試 | GitHub Actions (`ci.yml`) |
| 3. Build | 建立 Docker image | GitHub Actions (`docker-publish.yml`) |
| 4. Store | 儲存 image | GHCR |
| 5. Deploy | 在伺服器執行 image | Docker Compose on Lightsail |
| 6. Expose | 對外服務 | Caddy reverse proxy + 公開 IP |

### 4.2 元件說明

**你的筆電** = source of truth
- 撰寫程式碼
- `git push` → 觸發後續所有流程
- 不再從筆電直接部署

**GitHub repo** = 中央樞紐
- 儲存程式碼（Git）
- 執行 GitHub Actions
- 儲存變數/secrets（如 `VITE_ATTENDANCE_API_URL`）

**GitHub Actions** = 自動化工人

- `ci.yml` — 每次 PR / push 到 `main`
  - 安裝 Python 依賴
  - 執行 `pytest`
  - 編譯 web bundle（確認能編過）
  - **不**推送 image（僅為健康檢查）

- `docker-publish.yml` — push 到 `main` 或 version tag 時
  - 再次執行測試
  - 從 `apps/api/Dockerfile` 建立 API image
  - 從 `apps/web/prod.Dockerfile` 建立 Web image
  - 在 build 時烘焙 `VITE_ATTENDANCE_API_URL`
  - 推送兩個 image 到 GHCR

**GHCR** = Docker image 倉庫
- 免費 image 託管
- 位址：`ghcr.io/<owner>/<repo>/<image>:<tag>`
- 伺服器從這裡拉取 image
- Tag = version label（`:main`, `:v1.0.0`, `:sha-abc1234`）

**雲端伺服器** = 執行 app 的電腦
- 持續運行、公開 IP、可從網際網路存取
- Ubuntu Linux（雲端 VM，例如 AWS Lightsail；實際區域與主機細節僅內部維運文件記載）
- 已安裝 Docker

**Docker Compose** = 編排器
- 讀取 `deploy/docker-compose.prod.yml`
- 啟動 4 個 container：db, api, web, caddy
- 自動重啟崩潰的 container（`restart: unless-stopped`）

**Caddy** = 流量指揮官
- 監聽 port 80（公開）
- `/` → web container
- `/api/*` → api container
- 沒有 Caddy，瀏覽器無法在同一 URL 下同時存取 web + api

**Postgres** = 資料庫
- 儲存登入 users、units、attendance events
- 存在 Docker volume → 重啟後資料仍在
- `first-boot.sh` **不會**自動種子；需手動 `exec api python seed.py`

### 4.3 完整生命週期

```
1. 在筆電編輯 Vue 檔案
   ↓
2. git push origin main
   ↓
3. GitHub 收到 push → 觸發兩個 workflow
   ↓
4. ci.yml: pytest + web build ✅
   ↓
5. docker-publish.yml:
   a. pytest 通過
   b. Build API image → push to ghcr.io/.../api:main
   c. Build Web image → push to ghcr.io/.../web:main
   ↓
6. SSH 進入 Lightsail 伺服器
   ↓
7. cd ~/aqua-attendance/deploy && sudo ./update.sh
   ↓
8. update.sh 執行:
   a. docker compose pull → 拉取最新 image
   b. docker compose up -d → 以新 image 重啟
   ↓
9. 舊 container 停止，新 container 啟動
   ↓
10. 使用者在 http://<server-ip> 看到新版本
```

### 4.4 日常操作

**推送新程式碼**
```bash
git add .
git commit -m "your message"
git push origin main
```
等待 **Publish container images** workflow → green ✅

**部署新版本到伺服器**
```bash
# SSH 進入 Lightsail
sudo ./update.sh
```

**檢查伺服器狀態**
```bash
sudo docker compose -f docker-compose.prod.yml --env-file .env ps
```

**查看 log（排查問題）**
```bash
sudo docker compose -f docker-compose.prod.yml --env-file .env logs api --tail=50
sudo docker compose -f docker-compose.prod.yml --env-file .env logs web --tail=50
sudo docker compose -f docker-compose.prod.yml --env-file .env logs caddy --tail=50
sudo docker compose -f docker-compose.prod.yml --env-file .env logs db --tail=50
```

**重啟全部**
```bash
cd ~/aqua-attendance/deploy
sudo docker compose -f docker-compose.prod.yml --env-file .env restart
```

**種子 users + sample units（空 DB 或重置後）**
```bash
sudo docker compose -f docker-compose.prod.yml --env-file .env exec api python seed.py
```

### 4.5 常見問題與修復

**API container 不斷重啟 → `ModuleNotFoundError: No module named 'app'`**

在 `deploy/docker-compose.prod.yml` 的 `api.environment` 加入 `PYTHONPATH: /app`。

**Alembic 嘗試連線 `127.0.0.1:5432` 而非 `db`**

新增同步 URL：
```yaml
DATABASE_URL_SYNC: postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB}
```

**登入回傳 "Invalid email or password"（MSW 攔截）**

在 `apps/web/src/plugins/fake-api/index.ts`：
```ts
if (import.meta.env.PROD || import.meta.env.VITE_USE_MSW === 'false')
  return
```
Commit、等待 publish、執行 `sudo ./update.sh`。瀏覽器強制重新整理（Ctrl+Shift+R）。

**登入仍失敗 → service worker 快取**

瀏覽器 DevTools → Application → Service Workers → Unregister，然後重新整理。

**`docker compose ps` 報 permission denied**

使用 `sudo docker compose ...`，或：
```bash
sudo usermod -aG docker $USER
exit  # 重新 SSH 登入
```

**Image pull 失敗：`...: not found`**

`.env` 仍使用佔位符。設定：
```env
WEB_IMAGE=ghcr.io/<your-username-lowercase>/aqua-attendance/web:main
API_IMAGE=ghcr.io/<your-username-lowercase>/aqua-attendance/api:main
```

**SSH 長指令中斷連線**

記憶體不足。增加 swap：
```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

---

## 5. 已知缺口

> 程式碼層級已知問題嘅單一參考來源（SSOT）。已解決項目嘅歷史見 [CHANGELOG.md](../CHANGELOG.md)／git 歷史。

| 標記 | 含義 |
|------|------|
| 🔴 High | 上線前或盡快處理 |
| 🟡 Medium | 上線前應補 |
| 🟢 Low | 可延後 |
| ⚠️ 設計取捨 | 已知但刻意接受的 trade-off |

### 學費／課程 — 刻意尚未做

> 計價在 SKU、班次名冊、按月 Generate **已做**。堂費（per_session）由 `enrollment_purchases` 記錄追蹤：報名記「買咗幾多堂 × 每堂價」，出單主要經 **Manual invoice** 揀學生後一鍵加入未出單 package（私補場景），Generate 亦會補收未出單購買；**不再看出勤**。手動發票已落庫（`kind=manual`），發票編號每中心獨立系列，列印已做。仍然延後的是 **#M24**。

| # | 尚未做 | 現況 | 影響 |
|---|--------|------|------|
| **#M24** | 把帳單發給家長 | 後台 `draft` → `issued` → `paid`；列印發票已做（2026-09-15） | 沒有 WhatsApp／電郵發送 |
| — | Vuexy `/apps/invoice` | AQUA 模板假資料 | **不是**學費系統（見 **D5**） |

建議下一件產品工作：**#M24 發送**。

### ⏸ 暫緩（用戶決定暫不做）

#### #H6 午休（break）未從工時扣除

- **位置**：`apps/api/app/services/overtime.py:calculate_workday`、`apps/api/app/services/summary_generator.py`
- **問題**：`calculate_workday` 只計算 `first_check_in → last_check_out` 總時長，**未扣除午休**。`total_break_minutes` 欄位已在 migration 029 移除。
- **影響**：9:00–18:00 出勤會被算成 9 小時 regular（含午休），有時薪的 staff 薪資會**多算**。
- **現況**：2026-12-01 用戶決定暫時不做。要做時先定規則（全公司固定扣、超過幾小時才扣、每個 Team 各自設定，或跟更表），每個 Team 設定要新 migration。

### 🟡 Medium — 部署與維運

#### #M1 Caddy 未等 api/web healthy 先啟動

- **位置**：`deploy/docker-compose.prod.yml`
- **現況**：API image（`apps/api/Dockerfile`）和 Web image（`apps/web/prod.Dockerfile`）已有 `HEALTHCHECK`，`docker ps` 看得到 healthy／unhealthy。正式機 compose 是手動複製的，所以 healthcheck 放 image 入面，不用改 compose。
- **問題**：Caddy `depends_on` 仍然只等容器啟動，未用 `condition: service_healthy`。
- **建議**：如果要改，要知道 API 不 healthy 時 `docker compose up` 會連 Caddy 都不啟動，Web 也打不開。

#### #M2 API 容器以 root 執行

- **位置**：`apps/api/Dockerfile`
- **問題**：無 `USER`。
- **注意**：三台機現有 `uploads` volume 內的檔案都是 root 擁有。直接加 `USER` 會令上傳失敗。
- **建議**：加非 root user 時，部署前先在每台機跑一次 `docker compose -f docker-compose.prod.yml exec api chown -R <uid>:<gid> /data/uploads`，再拉新 image。

#### #M3 無日誌 / 監控 / 追蹤

- **問題**：無 `logging`/`structlog` 設定、無 Sentry、無 request ID。
- **建議**：加結構化 logging + request ID middleware；接 Sentry（可選）。

#### #M4 CSV 匯出非真串流

- **位置**：`apps/api/app/services/attendance.py`
- **問題**：已改為分頁載入（`CSV_EXPORT_PAGE_SIZE`），但仍將所有事件累積到 `all_events` list 後再一次寫入 `StringIO`，非真正串流。
- **現況**：已改善（分頁讀取 + 上限 `CSV_EXPORT_MAX_ROWS`），但 `StringIO` 仍會佔用與資料量成正比的記憶體。
- **建議**：改為逐頁 yield 寫入 generator，真正串流。

#### #M32 Job Management 第 3 階段（待做）

- **位置**：`apps/api/app/services/timesheets.py`、`app/routers/jobs.py`、`apps/web/src/components/attendance/jobManagement/`
- **問題**：第 1、2 階段完成後，用戶要求記住並之後再做以下項目。
- **建議**：
  - OTL 改為累計結餘，並可輸入期初結餘。
  - CPD 按每人每年累計，對照 20 小時。
  - 經理可新增及修改自己 Team 的 Engagement；Engagement 支援 Excel 匯入。
  - 只有該 Engagement 指定的經理、合夥人或 EQR 可選對應角色。
  - 週末填正常工時要提示；同一日合計上限 24 小時；非收費行清走殘留的角色和階段；全選時略過審批人自己的行。

#### #M31 手機 CPA APK 仍指向 CPA 站 `35.73.36.116`

- **位置**：`apps/mobile` 的 `preview-cpa`／`production-cpa`
- **問題**：CCTH（`18.177.165.166`）已是另一個 CPA 品牌站，但 CPA APK 仍連 `35.73.36.116`。
- **建議**：若 CCTH 也要用手機掃描，另做一套 APK 或讓用戶在說明頁選站。未改之前不要把現有 CPA APK 改指向 CCTH。

#### #M30 空資料庫無法一次跑完 migration 058

- **位置**：`apps/api/alembic/versions/057_invoice_job_options.py`、`058_team_scope.py`
- **問題**：057 寫入沒有 Team 的發票 Job 名稱。058 在沒有任何 Team 時不會把這些列抄到 Team，接著把 `location_id` 改成必填，空庫會失敗，API 起不來。
- **建議**：058 在沒有 Team 時刪掉或略過 `location_id` 仍是空的目錄列。修好前，空庫要先升到 057，清掉這些列，再升到 head。

#### #M27 換圖／Remove 唔會刪舊上傳檔

- **位置**：`apps/api/app/routers/uploads.py`、Docker volume `uploads`
- **問題**：換 Location 照片或商品圖、或者按 Remove，舊檔仍然留喺 `uploads` volume，硬碟同備份（`uploads_*.tar.gz`）會慢慢變大。
- **建議**：定期掃描 DB 未引用嘅 key 再刪；或者換圖時刪舊檔。

#### #M26 Inventory 已搬去 `aqua-erp-suite`，本 repo 待移除

- **位置**：inventory 全部程式碼（`apps/api/app/{models,routers,schemas,services}/inventory*.py`、`tests/test_inventory*.py`、`seed_inventory.py`、`apps/web/src/{pages,components}/attendance/inventory/`、`apps/web/src/api/attendance/inventory*.ts`、`start-inventory.ps1`、§1.14）
- **問題**：2026-11-12 起 inventory 改喺新 repo `KendrickLaii/aqua-erp-suite` 開發（從 `07f1753` 複製，連 history）。本 repo 只做 attendance。程式仍然留住，未刪。
- **現況（2026-12-03）**：`Ubuntu-testing-deploy` 已經改拉 `aqua-erp-suite` 的 image。CPA（`Ubuntu-Aqua-Attendance-Demo`，`35.73.36.116`）、CCTH（`ccth-erp`，`18.177.165.166`）同補習社（`Ubuntu-Aqua-Attendance`，`57.180.114.85`）繼續拉本 repo 的 `:main`。Inventory 新功能只在 `aqua-erp-suite` 做，本 repo 不加不改。
- **建議**：開 `refactor/remove-inventory` 分支移除程式碼。**保留** migration 042–055（中間夾住 attendance 嘅 050，正式機 DB 已到 055），DB 表亦暫留；要 drop 表另開 migration，先備份。連帶要改：`services/doc_numbers.py`（用 `InventoryCounter`，先確認無其他用途）、`tests/conftest.py`（`enable_inventory`、`mirror_warehouse`）、`tests/test_feature_flags.py`、`/api/features` 同 `useFeatureFlags`、`config.py` 嘅 `INVENTORY_*`、`main.py` alerts loop、`useInventoryLinePicker.ts`、`styles.scss` inventory 樣式、側欄 Inventory 群組、`models/__init__.py`。（2026-11-12 記錄，待做）

### 🟡 Medium — 安全與架構

#### #M6 Refresh token 存非 HttpOnly cookie

- **位置**：`apps/web/src/utils/attendanceSession.ts`
- **問題**：Web 用 `useCookie('refreshToken')`（JS 可讀），大型模板依賴樹增加 XSS 面。Mobile 用 SecureStore 已 OK。
- **建議**：HttpOnly cookie 已有。Secure 跟這次請求是不是 HTTPS，不要因為 `ENV=production` 就加。JS 可讀的 `refreshToken` 仍然留住。

#### #M9 測試覆蓋缺口

- **問題**：RBAC 僅部分覆蓋（`tests/test_team_scope.py` 已有跨 Team 403 案例：報名、員工薪資、學生 profile、出勤彙總、發票 Generate、薪資刪除）；無 refresh 競態測試；Generate advisory lock 只在 PostgreSQL 生效，SQLite 測試測不到；Web 只有 `src/utils/*.test.ts`（`node:test`，未接 CI），Mobile 只有 3 個 utils 測試。
- **建議**：補完整 RBAC 矩陣 + 並發 refresh 測試；Web 加 Vitest 關鍵路徑。

### 🟡 Medium — Summaries / Payroll

#### #M11 Generate orphan 清理（已實作，保留 seed）

- **位置**：`apps/api/app/services/summary_generator.py`
- **現況**：Generate 會刪除當月無可用 check-in 的彙總列；**不刪** `calculation_method=seed`（`python seed.py --summaries`）。若同日後來有真實事件，會被 upsert 成 `standard` 並可再參與 orphan 清理。

#### #M12 無 cron 自動月度 Generate

- **問題**：Summaries 與 Payroll 的 Generate 均需手動觸發。
- **建議**：月度 Generate cron + 結構化 logging。

#### #M13 Holiday 無獨立 chip

- **位置**：`apps/web/src/pages/attendance/summaries.vue`
- **問題**：Holiday 僅在狀態欄顯示文字，無獨立篩選 chip（如同 Weekend chip）。
- **建議**：新增 Holiday chip 前端篩選。

#### #M14b Attendance timezone = Asia/Hong_Kong（已對齊）

- **現況（2026-07-17）**：後端共用 `app/attendance_tz.py`（掃描跨日、OT 關門、日界 23:59、Generate 分日）；Web / Mobile 篩選與顯示用同一時區。舊 Day-end 若曾寫 **UTC 23:59**，在 Log「Today」可能落在隔天早上——用 All time + Source=Auto checkout 可查。
- **勿再假設**：`.date()` on UTC、ISO `slice(0,16)`、或 `date.today()` 等於出勤日。

#### #M14 Auto checkout **不是**完整自動版

> ⚠️ 開發者常見誤解：看到 `auto_checkout` 服務、Dashboard「Day-end checkout」、或 Generate 會補 23:59 簽退，就以為「每晚會自動跑完」。**目前沒有排程；上線前不可當成已完成的自動系統。**

| 已實作 | 未實作 |
|--------|--------|
| 共用 helper：`make_day_boundary_checkout_event`（23:59、`source=auto_checkout`） | **無** 23:59 cron / scheduler / worker |
| 手動 `POST /api/auto-checkout/run`（Dashboard Day-end） | **無** 00:00 自動把 `attendance_status` 重設為 `checked_out` |
| Generate 對**過去日期**缺簽退時補日界 `check_out` | 關門時間（`business_hours.close`）**不會**觸發簽退（只用於 OT / UI 標籤） |
| `GET /api/auto-checkout/status` + 仍 checked_in 清單 | 隔夜仍 `checked_in` 會一直掛著，直到手動 Day-end 或隔日 Generate 回填 |

- **位置**：`apps/api/app/services/auto_checkout.py`、`routers/auto_checkout.py`、Dashboard Day-end、`summary_generator.py`
- **設計意圖**：日界 23:59 兜底，非關門時間；避免忘記簽退造成 OT 虛高（見 §10.1）。
- **現況**：邏輯與手動／Generate 路徑已對齊，但**不會自己跑**。Router 註解裡「Normally run by a scheduled job」是目標態，不是現況。
- **決定（2026-12-01）**：用戶決定**不加排程**，維持 Dashboard 手動 Day-end 同 Generate 回填。文件與 UI 文案繼續標明「手動／回填」。

#### #M15 Payroll 必須先手動 Generate summaries（過期警告 ✅ 已實作）

- **位置**：`apps/api/app/services/payroll_generator.py`
- **問題**：Payroll generate 只讀 `attendance_summaries`。如果 admin 忘記先 Generate summaries，Payroll 會用**過期彙總**算薪水。
- **現況（過期警告已補，2026-07-22）**：`detect_stale_summary_units()` 會比對每個 unit 該月 events 的最後異動時間（`created_at` / `voided_at`）vs summaries `updated_at`，`POST /payroll-records/generate` 回傳 `stale_summaries`（reason=`outdated` 或 `no_summary`），前端顯示黃色警告提示先重新 Generate summaries。
- **待辦（可選）**：Payroll generate 前**自動**觸發 summary generate（同交易），免去手動兩步驟。

#### #M21 Legacy constraint/index 名稱未清理

- **位置**：DB constraints 和 indexes
- **問題**：`units` 表的 PK 仍為 `products_pkey`、`ix_products_code` 索引未改名；`unit_scan_locations` 表有舊的 `product_allowed_locations_*` constraint 與新的 `unit_scan_locations_*` constraint 並存；`attendance_events` 表有舊索引 `ix_attendance_events_product_recorded`（ORM 已叫 `ix_attendance_events_unit_recorded`）。
- **影響**：不影響功能，但影響可維護性和 DB 工具的可讀性。
- **建議**：在未來的 migration 中統一重新命名。

#### #M24 學費發票未接 WhatsApp／對外發送

- **位置**：Web `/attendance/invoices`；無發送 API
- **問題**：發票只存在管理後台（draft → issued → paid）。2026-09-15 起可列印 PDF（Issue 後自動開、舊單可 Reprint），但仍沒有把帳單主動推給家長的管道。
- **建議**：在 issued 之後接既有通知／WhatsApp 流程，不要把 Vuexy `/apps/invoice` 當發送層。

### 🟢 Low — 前端改善

#### #L2 硬刷新 CASL ability 短暫遺失

- **位置**：`apps/web/src/composables/useAttendanceCaslSync.ts`
- **問題**：靠 `watch(immediate)` 修復，但時序脆弱。
- **注意**：不能直接搬去 router guard。`plugins/1.router` 比 `plugins/casl` 先載入，硬刷新時第一次導航 guard 拿不到 ability。
- **建議**：要改就在 CASL plugin 建立 ability 時，直接從 `userData` cookie 的 role 計規則（`attendanceRoleToCaslRules`），不要只讀 `userAbilityRules` cookie。

#### #L3 AQUA 模板死代碼

- **位置**：`apps/web/src/pages/{apps,front-pages,pages,dashboards,…}/`、`src/views/demos/`
- **現況**：`plugins/1.router/guards.ts` 只放行 `/attendance*`、`/staff/*`、`/login`、`/not-authorized`、根目錄和 404，其他模板網址一律導去 Dashboard。檔案仍留住。
- **建議**：之後整批刪除，連同只有模板用的套件（TipTap、FullCalendar、Mapbox、ApexCharts 等）。

#### #L4 列表端點無排序參數

- **位置**：多個 list endpoint
- **問題**：固定排序（如 `created_at desc`），未開放 client 控制。
- **建議**：加入 `sort_by` / `sort_order` query 參數。

### 🟢 Low — API 改善

#### #L6 `recorded_by_user_id` 無 FK 載入

- **位置**：CSV/列表查詢
- **問題**：只存 UUID，未 join user 顯示姓名。
- **建議**：查詢時 eager load user 關係。

#### #L7 Seed 可選 `--no-summaries`

- **位置**：`apps/api/seed.py`
- **問題**：`python seed.py` 預設寫入 summaries。已有 `--summaries` flag（僅 summaries），但無反向的 `--no-summaries` flag。
- **建議**：加 `--no-summaries` flag。

#### #L8 Items CSV 未支援產品／規格欄位

- **位置**：`apps/api/app/routers/inventory.py` Items CSV export／import
- **問題**：CSV 已有 `brand` 同分類路徑（054），但冇 `product_code`／`variant_attrs` 欄；匯出會失去產品歸屬，匯入亦無法建立或更新 SKU 嘅產品同規格。
- **建議**：加 `product_code`（按 `inventory_products.code` 對應）同 `variant_attrs`（JSON 或 `key:value;…`）兩欄，並套用同 API 一樣嘅驗證。

#### #L9 Inventory 未有 BOM（物料清單）

- **位置**：Inventory 模組（`apps/api/app/models/inventory.py`、`apps/api/app/routers/inventory.py`、Items 頁）
- **問題**：未能定義「一件貨由邊啲 SKU 組成」，例如新生套裝 = 1 × `TSHIRT-M` + 2 × `BOOK-A4` + 1 × `PENCASE`。SPU／SKU（Migration 053）已經落地，BOM 係下一步。
- **建議**：新表 `inventory_bom_lines`（`parent_item_id`、`component_item_id` 都 FK `inventory_items.id` RESTRICT、`quantity`；unique (`parent_item_id`, `component_item_id`)；禁止自己引用自己同循環）。零件一律引用 SKU id，唔引用 SPU。開工前要同用戶拍板：
  1. 扣庫存方式：賣套裝時即時扣零件（套裝唔入庫），定係先「組裝」入庫成品再賣；
  2. 套裝成本點計（零件 `avg_cost` 加總，定手填）；
  3. 是否容許 BOM 多層（套裝入面再有套裝）；
  4. 拆裝／退貨時零件點樣還原庫存。

#### #L10 單品暫時唔可以轉做多規格貨品

- **位置**：`apps/api/app/routers/inventory.py`（`PATCH /items/{id}`、`PATCH /products/{id}`）、Items 頁貨品彈窗
- **問題**：已建立嘅單品（冇 `product_id`）喺貨品彈窗唔可以開「多個規格」；要轉換只可以新建產品再逐個 `PATCH /items/{id}` 掛上 `product_id`＋`variant_attrs`。多規格貨品亦唔可以改返單品。
- **建議**：加轉換端點（例如 `POST /items/{id}/convert-to-product`），喺同一 transaction 建立產品、將該 item 變成第一個 SKU（保留 `id` 同庫存／單據），再補其他規格。

#### #L11 手動發票彈窗嘅班價仍然寫死 `HK$`

- **位置**：`apps/web/src/components/attendance/invoices/InvoiceManualDialog.vue`（`manualClassOptions` 副標題同未出單堂費包 chip 模板）
- **問題**：「Add Item」下拉副標題同 unbilled package chip 顯示班價時寫死 `HK$`，唔跟發票所揀幣種
- **建議**：顯示發票所選幣種；或等 SKU 有自己嘅幣種欄位後，改為顯示班價本身嘅幣種

#### #L13 Inventory 之後會移走

- **位置**：Inventory 模組（`apps/api/app/models/inventory*.py`、`apps/web/src/pages/attendance/inventory/`）
- **問題**：測試機同本地已關掉（`INVENTORY_ENABLED=false`，CPA 側欄隱藏）。程式同資料表仍然留住，未刪。
- **建議**：確認冇人再用之後，再拆路由、頁面同 042 起的 inventory migrations。未拆之前唔好再加功能。

#### #L12 CPA 退款單列印唔支援版本選擇同 Remark 1

- **位置**：`apps/web/src/utils/printTuitionCreditNote.ts`、`InvoiceManualDialog.vue`（`printManualInvoice`）
- **問題**：總額為負嘅發票一律用共用 credit note 版面，所以 CPA 嘅列印版本選擇冇作用，Remark 1（`top_notes`）亦唔會印；但手動發票彈窗對退款單仍然彈出版本選擇
- **建議**：做 debit-note 風格嘅 credit 版面，或退款單唔彈版本選擇

#### #L17 Credit note 不沖減原發票

- **位置**：`tuition_invoices`、Invoices To collect、收條
- **問題**：Credit note 與原發票分開，To collect 和收條仍用原發票全額。
- **建議**：之後若要做應收，再讓連結的 Credit note 減少未收。

#### #L18 Receipt 顯示每位客戶結餘

- **位置**：`apps/web/src/pages/attendance/receipts/index.vue`
- **問題**：只顯示已收金額，沒有客戶未收結餘。
- **建議**：按客戶合計未付發票。

#### #L19 部分收款

- **位置**：`apps/api/app/routers/tuition_receipts.py`、`tuition_receipt_invoices`
- **問題**：一張發票只能被一張有效收條全數結清。
- **建議**：允許分次收款，並留下未收餘額。

#### #L20 AR aging

- **位置**：Invoices / Receipts
- **問題**：沒有帳齡報表。
- **建議**：在沖減和部分收款之後再做。

#### #L21 Location 營業時間仍用原生時間框

- **位置**：`LocationHoursEditor.vue`
- **問題**：Windows 英文環境可能顯示 12 小時制。
- **建議**：跟 Shift 一樣改成 `HH:mm`。

#### #L16 Debit note 明細太多時整段往下排

- **位置**：`apps/web/src/utils/printTuitionDebitNote.ts`
- **問題**：CPA 一張單最多 100 行。超過一頁時，表格、Total、Remark 2、到期句、付款和簽名會整段往下排。簽名線前面的 28mm 空位會把簽名推到下一頁。第二頁不會重印信頭和欄位標題。
- **建議**：之後再做分頁。每頁重印信頭（ABC 含漸層橫線）和欄位標題。Total、付款和簽名只放最後一頁。現有字級、Amount 34mm、半行和簽名距保持不變。

#### #L15 工時列 API 接受已停用的 Reference List 項目

- **位置**：`apps/api/app/services/timesheets.py` `validate_entry`／`_item`
- **問題**：Web 只列出啟用中的項目，但 API 沒有檢查 `is_active`，直接呼叫仍可選已停用的類別、角色、階段或地點。
- **建議**：新增或修改工時列時拒絕已停用項目；舊列保留原值。

### ⚠️ 設計取捨（已知且接受）

| # | 項目 | 說明 |
|---|------|------|
| D1 | QR token 無過期 | 設計上無 `exp`，靠 `qr_token_version` 手動輪替。洩漏後在輪替前一直有效。 |
| D2 | 登入撤銷所有 refresh token | `login` 呼叫 `revoke_all_refresh_tokens_for_user` → 單一 session，手機登入會踢掉 Web。 |
| D3 | Mobile 無離線處理 | 所有網路失敗直接顯示 "Cannot reach API"。除非有實際斷網需求，否則不優先。 |
| D4 | Weekend 篩選為前端 | 明細層 Weekend chip 為前端篩選已載入列；Complete/Incomplete 走 API `is_complete`。 |
| D5 | 學費與 Vuexy invoice 模板分離 | 真實帳單是 `tuition_invoices`。`/apps/invoice` 仍為 AQUA 假資料，不應當產品功能。 |

### 優先行動計劃

**暫緩**：午休扣除（#H6）、自動簽退排程（#M14），都是用戶決定暫不做。

**上線前應補（Medium）**
1. Caddy 等 healthy、API 非 root ⬜（#M1、#M2；healthcheck 已加入 image）
2. 結構化 logging + request ID ⬜（#M3）
3. CSV 真串流 ⬜（#M4）
4. 補 RBAC 矩陣 + refresh 競態測試 ⬜（#M9）
5. Payroll 前自動 Generate summaries（過期警告已有）⬜（#M15）
6. 學費發票對外發送（WhatsApp）⬜（#M24）
7. 移除 Inventory ⬜（#M26，測試機已改拉 `aqua-erp-suite`，可以從本 repo 刪程式）

**可延後（Low）**
8. Refresh token 改 HttpOnly cookie ⬜（#M6）
9. 前端區分 admin/superadmin ✅（店長可以管自己 Team 的 `user` 帳號，看不到 Audit Logs，不能刪帳號；一般員工另外看不到薪資和更表）
10. 刪除模板檔案和導覽列模板元件 ⬜（#L3、#L14）
11. mobile EAS build/release automation ⬜

**其他未解技術債**：Mobile My QR tab 為說明 placeholder（deferred）；Mobile M3.5 unit QR 待排；S3/R2 圖片儲存延後。

已解決（詳見 CHANGELOG／git 歷史）：#H1–#H5、#M5、#M7、#M8、#M10、#M16、#M17、#M18、#M19、#M20、#M22、#M23、#M25、#M29、#L5、#F1、API 錯誤格式統一、product→unit 重構、profile 欄位搬移、void 端點、Summaries/Payroll 主從式重構、前端對齊 Batch 1–4、Location photo 上傳、`unit_type` 白名單等。

---

## 6. 運維手冊

> 故障排查與日常維運手冊。所有指令在 **生產主機** 的 `deploy/` 目錄執行（需有 `.env` 與 `docker-compose.prod.yml`）。

### 6.1 快速健康檢查

```bash
cd deploy

# 服務狀態
docker compose -f docker-compose.prod.yml ps

# API 健康（含 DB 連線檢查）
curl -fsS http://localhost:8000/api/health        # 容器網路內
curl -fsS https://<API_DOMAIN>/api/health          # 經 Caddy 對外

# 即時日誌（最後 100 行 + 跟隨）
docker compose -f docker-compose.prod.yml logs -n 100 -f api
```

`/api/health` 回傳：
- `{"status":"ok","database":"ok"}` → 正常
- HTTP 503 `Database unavailable: ...` → API 起來了但連不到 DB（見 §6.2）

### 6.2 API 容器起不來 / 一直重啟

**症狀**：`docker compose ps` 顯示 `api` 為 `restarting` 或 `exited`。

```bash
docker compose -f docker-compose.prod.yml logs -n 200 api
```

| 日誌訊息 | 原因 | 處理 |
| ---------- | ------ | ------ |
| `SECRET_KEY must be at least 32 characters...` | `ENV=production` 但密鑰是佔位符或太短 | 在 `.env` 設真實值：`openssl rand -hex 32`，然後 `docker compose ... up -d api` |
| `Can't connect to ...:5432` | DB 尚未就緒或連線字串錯 | 見 §6.3 |
| `alembic ... Target database is not up to date` | Migration 報錯 | 見 §6.4 |
| `Address already in use` | 連接埠衝突 | `docker compose ... down` 後重起 |

啟動指令會先跑 `alembic upgrade head` 再起 uvicorn。Migration 失敗會導致容器退出。

**重啟單一服務**：
```bash
docker compose -f docker-compose.prod.yml up -d --force-recreate api
```

### 6.3 資料庫連不上（`/api/health` 回 503）

```bash
# DB 容器是否健康
docker compose -f docker-compose.prod.yml ps db

# DB 內部就緒檢查
docker compose -f docker-compose.prod.yml exec db pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"

# DB 日誌
docker compose -f docker-compose.prod.yml logs -n 100 db
```

檢查清單：
1. `.env` 的 `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` 與 API 的 `DATABASE_URL` 一致
2. DB healthcheck 是否 `healthy`（api `depends_on: condition: service_healthy`，DB 不健康 API 不會起）
3. 磁碟是否滿（見 §6.6）— Postgres 寫不進會拒絕連線
4. `pgdata` volume 未損壞：`docker volume inspect deploy_pgdata`

### 6.4 資料庫遷移（migration）問題

```bash
# 目前 DB 版本
docker compose -f docker-compose.prod.yml exec api alembic current

# 最新可用版本（目前最新為 072）
docker compose -f docker-compose.prod.yml exec api alembic heads

# 手動升級到最新
docker compose -f docker-compose.prod.yml exec api alembic upgrade head

# 升級時看詳細 SQL
docker compose -f docker-compose.prod.yml exec api alembic upgrade head --sql
```

| 情境 | 處理 |
| ------ | ------ |
| `current` 落後於 `heads` | 跑 `alembic upgrade head` |
| 升級中途失敗 | 先看錯誤；**升級前務必有備份**（§6.5）。必要時 `alembic downgrade -1` 回退一步後修正 |
| 很舊的 DB（含 003 之前 `user_id` attendance 列） | 可能需手動遷移 |

> 註：Migration 編號從 013 跳到 025（中間為分支開發合併）。`032_rename_products_to_units.py` 完成 product → unit 重新命名。目前 Alembic **head 為 072**（072 更表模板 `location_id` 可空；071 多位審批人、HR 覆核、工時歷史及 `job_settings`；070 Credit note `source_invoice_id`；069 發票 `annual_return_deadline`；068 職級 `can_supervise`（管 Team）及工時行 `entered_by_user_id`（代填人）；067 Client 的 Entity Category 及 HKEX Stock Code 存在 `student_profiles`；066 Job Management 工時 `timesheet_entries`；065 Job Management `jobs`；064 登入帳號連 Staff、員工審計職級及預設審批人；063 Job Management 下拉選項 `job_list_items`；062 學費草稿唯一鍵加上 `location_id`，CPA 同一學生同一月份可按服務 Team 各有一張草稿；061 申請更和正式更可記客戶；060 line item 編號改回每個 Team 各自唯一；059 上課日 `{}` 改回 `[]`；058 Team 指派、服務／Job／更表模板按 Team 分開；057 `invoice_job_options`；056 發票／收條 `currency`、發票 `top_notes`、薪資 `commission_other`；055 為 inventory 庫存異動 `effective_date`；054 為 inventory 品牌＋兩層分類；053 為 inventory 產品 SPU；052 為 inventory 倉庫同中心脫鉤；051 為 item `barcode`＋`other_cost`；050 為 staff 掃碼權限＋`recorded_by_unit_id`；049 加商品副圖；前序為 g2a5b8c1d3e4，tuition 發票 `uq_tuition_invoices_unit_period` 收窄至 `kind='tuition' AND status='draft'`——每學生每期最多一張未出草稿，補單可與已出單並存）。在大表上建索引可能花數秒~數分鐘；期間查詢仍可用。
>
> 本機開發請用 `python -m alembic upgrade head`（從 `apps/api`）。生產 container 內 `alembic` 已在 PATH，可用 `docker compose ... exec api alembic upgrade head`。

### 6.5 備份與還原

#### 手動備份
```bash
cd deploy
./backup.sh
# 產出 ./backups/<DB>_<timestamp>.sql.gz 同 ./backups/uploads_<timestamp>.tar.gz
# （上傳圖片，經 api 容器打包 /data/uploads），兩種各自保留最近 14 份
```

`api` 容器要在運行，否則 DB 備份完之後打包圖片那一步會失敗。

#### 還原（會先停 API、DROP 並重建 DB）
```bash
cd deploy
./restore.sh ./backups/<DB>_<timestamp>.sql.gz ./backups/uploads_<timestamp>.tar.gz
# 第二個參數可省略（只還原 DB）；無參數列出可用備份
```

⚠️ 還原是 **破壞性** 操作：會 `DROP DATABASE` 後重建；有第二個參數時會先清空 `/data/uploads` 再解壓。執行前確認選對檔案，並建議先跑一次 `./backup.sh` 留現況。

#### 排程備份（建議）
```bash
# crontab -e — 每天 03:00 備份
0 3 * * * cd /path/to/deploy && ./backup.sh >> ./backups/backup.log 2>&1
```

#### 驗證備份可用
定期在非生產環境跑一次 `restore.sh`，確認備份檔可成功還原（**備份未經還原測試不算備份**）。

### 6.6 認證 / 登入相關

| 症狀 | 可能原因 | 處理 |
| ------ | ---------- | ------ |
| 全部使用者一直被登出 | refresh token 失效、不同裝置重登入撤銷舊 session，或前端 refresh 流程異常 | 先檢查 `/auth/refresh` 回應與 `refresh_tokens`；單一使用者重登入會撤銷舊 refresh token 屬預期行為 |
| 登入後馬上 401 | access token 30 分過期 + refresh 失敗；或前後端時鐘偏移 | 確認主機時間 `date -u`，NTP 同步 |
| 手機登入後 Web 被踢 | 設計上 `login` 撤銷該用戶所有 refresh token（單一 session） | 預期行為 |
| 429 Too many requests | 命中限流（login 每帳號 5/min、每來源 300/min；refresh 每帳號 10/min；scan 30/min） | 正常防護；可在 `.env` 調限流值 |
| 掃 QR 回 `Invalid QR: token has been rotated` | QR 已被輪替（版本不符） | 在 Web 重新產生該 unit 的 QR |

重設某用戶密碼（無自助流程）：`superadmin` 可重設任何帳號；`admin` 可重設自己 Team 裡的 `user` 帳號（HR reviewer 除外）。最後手段才直接改 DB。

### 6.7 磁碟 / volume / 日誌膨脹

```bash
# 容器與 volume 用量
docker system df

# Docker 容器日誌大小（JSON file driver 預設無上限）
du -sh /var/lib/docker/containers/*/*-json.log 2>/dev/null | sort -h | tail
```

**日誌輪替（建議設定）** — 在 `docker-compose.prod.yml` 每個服務加：
```yaml
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
```

**清理**：
```bash
docker image prune -f          # 移除無用 image
docker builder prune -f        # 清 build cache
```

⚠️ 不要 `docker volume prune`，以免誤刪 `pgdata`。

### 6.8 TLS / 域名 / Caddy

```bash
docker compose -f docker-compose.prod.yml logs -n 100 caddy
```

| 症狀 | 處理 |
| ------ | ------ |
| 憑證取得失敗 | 確認 `APP_DOMAIN`/`API_DOMAIN` DNS 已指向本機 IP、80/443 對外開放；Caddy 需 80 做 ACME |
| 502 Bad Gateway | 後端 `web`/`api` 未健康；見 §6.1/§6.2 |
| 改了 Caddyfile 沒生效 | `docker compose ... up -d --force-recreate caddy` |

### 6.9 完整重啟 / 緊急回滾

```bash
cd deploy

# 平滑重啟全部
docker compose -f docker-compose.prod.yml up -d

# 回滾到先前的 image tag（GHCR）— 改 .env 的 API_IMAGE / WEB_IMAGE 指向舊 tag
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d

# 完整停機（保留資料 volume）
docker compose -f docker-compose.prod.yml down
```

⚠️ `down -v` 會刪除 volumes（含資料庫）— **絕不要在生產用 `-v`**。

### 6.10 升級前檢查清單（SOP）

1. `./backup.sh` 並確認備份檔產生
2. `docker compose ... pull` 拉新 image
3. `docker compose ... up -d`（會自動跑 `alembic upgrade head`）
4. `curl .../api/health` 確認 `database: ok`
5. 抽測：登入、掃一筆、看歷史、匯出 CSV
6. 觀察 `logs -f api` 幾分鐘無異常
7. 出問題 → §6.9 回滾 + 必要時 `./restore.sh`

---

## 7. Mobile 開發與發布

### 7.1 Sprint 計劃（Phase 1–4）

- **Phase 1 — 基礎修復** ✅ Done（M1.1–M1.6：admin/superadmin 角色、logout、entry point、401 refresh、FastAPI `detail` 解析）
- **Phase 2 — 與 Web 掃描對齊** ✅ Done（M2.1–M2.6：location picker、check-in/out 切換、result/history 顯示地點）
- **Phase 3 — 體驗與功能** 大部分 Done；**M3.5**（Mobile 顯示 unit QR，admin）仍**待排**
- **Phase 4 — 上線前**（open）：

| ID | 任務 | 負責人 | 狀態 |
| ---- | ------ | -------- | ------ |
| M4.1 | Production `EXPO_PUBLIC_API_URL` in EAS secrets | DevOps | ⬜ |
| M4.2 | EAS build profile（preview / production） | DevOps | ⬜ |
| M4.3 | API `alembic upgrade head` on server | DevOps | ⬜ |
| M4.4 | CORS / HTTPS API URL for builds | DevOps | ⬜ |
| M4.5 | End-to-end test matrix（devices） | QA | ⬜ |
| M4.6 | Internal distribution（TestFlight / APK） | Ops | ⬜ |


### 7.2 Mobile 目錄結構（2026-07 現況）

```text
apps/mobile/
├── App.tsx                  # 進入點
├── app/
│   └── index.tsx            # Expo Router 入口
├── src/
│   ├── screens/             # 畫面（Login, Scanner, History, MyQR）
│   ├── services/            # API client（auth, attendance, locations, api）
│   ├── components/          # 共用元件
│   ├── navigation/          # 導航配置
│   ├── theme/               # 主題設定
│   ├── i18n/                # 多語系
│   └── utils/               # 工具函式
├── assets/                  # 靜態資源
├── scripts/                 # 輔助腳本
├── eas.json                 # EAS Build 配置（補習社 preview/production；CPA preview-cpa/production-cpa）
├── app.json                 # Expo 靜態配置
├── app.config.js            # 依 EXPO_PUBLIC_APP_VARIANT 覆寫名稱同套件 id
└── package.json
```

### 7.3 API ↔ Mobile endpoint 對照表

| 功能 | Method | Path | Auth |
| ------ | -------- | ------ | ------ |
| Login | POST | `/auth/login` | Public |
| Logout | POST | `/auth/logout` | Public（body: refresh_token） |
| Refresh | POST | `/auth/refresh` | Public |
| Me | GET | `/auth/me` | Bearer |
| Locations list | GET | `/locations` | Admin |
| Scan | POST | `/attendance/scan` | Admin |
| History | GET | `/attendance` | Admin |
| QR token | GET | `/qr/token/{unit_id}` | Admin |

### 7.4 Web 與 Mobile 功能對照

| 功能 | Web（`attendance/`） | Mobile |
| ------ | --------------------- | -------- |
| Login | ✅ | ✅ |
| Logout revokes refresh | ✅ | ✅ |
| Scan 簽到/簽退切換 | ✅ | ✅ |
| Scan location select | ✅ | ✅ |
| Scan 手動貼上 token | ✅ | ❌（僅 camera） |
| QR 顯示（per unit） | ✅ | ❌（web only） |
| Unit / user / location CRUD | ✅ | ❌ |
| CSV export | ✅ | ❌ |
| Dashboard stats | ✅ | ❌ |
| Summaries（月度彙總） | ✅ | ❌ |
| Payroll（薪資管理） | ✅ | ❌ |
| Notifications | ✅ | ❌ |
| Audit logs | ✅ | ❌ |

### 7.5 Mobile 發布檢查清單

#### 後端準備
- [ ] `python -m alembic upgrade head` on production DB（migrations through `d4b8e2a1c7f0`，含學費收條、收條 adjustments、credit note `payable_to_name`／`payee_name`）
- [ ] `ENV=production` with strong `SECRET_KEY` and `QR_SECRET`
- [ ] 透過 Web User Management 建立 admin users
- [ ] Health check：`GET https://<api-host>/api/health` → `{"status":"ok","database":"ok"}`
- [ ] Location Management 至少有一個 **active** location

#### API URL for mobile builds
- [ ] Production API base 以 `/api` 結尾，如 `https://attendance.example.com/api`
- [ ] HTTPS only
- [ ] `CORS_ORIGINS` 包含 web origin

兩套 APK，套件 id 不同，可以同時安裝。說明頁環境字：`35.73.36.116` 顯示 **CPA**，`57.180.114.85` 顯示 **補習社**。舊 UAT host `3.114.114.143` 仍顯示 UAT。

| Profile | 版本 | `EXPO_PUBLIC_API_URL` | `EXPO_PUBLIC_APP_VARIANT` | 名稱 / 套件 |
| --------- | ------ | ---------------------- | --------------------------- | ------------- |
| `preview`、`production` | 補習社 | `http://57.180.114.85/api` | `aqua` | AQUA Attendance / `com.aqua.attendance` |
| `preview-cpa`、`production-cpa` | CPA | `http://35.73.36.116/api` | `cpa` | AQUA ERP / `com.aqua.erp` |

#### Build 配置
- [ ] `apps/mobile/package.json` → `"main": "expo/AppEntry.js"`
- [ ] `npm install` in `apps/mobile`
- [ ] 配置 `app.json` / `app.config`：`name`、`slug`、`ios.bundleIdentifier`、`android.package`
- [ ] EAS project（`eas.json`）

建議指令：
```bash
cd apps/mobile
eas build --platform android --profile production
eas build --platform android --profile production-cpa
eas build --platform ios --profile preview
```

#### 發布前手動測試矩陣

| # | 測試案例 | admin | superadmin | 預期結果 |
| --- | ---------- | ------- | ------------ | ---------- |
| 1 | Login | ✅ | ✅ | Tabs: My QR, Scan, History |
| 2 | Scan + location + 簽到 | ✅ | ✅ | 201 event，modal 顯示 location |
| 3 | Scan 簽退（same unit） | ✅ | ✅ | Second event，status OUT |
| 4 | Debounce 雙掃（<3s，same action） | ✅ | ✅ | 回傳同一 event id |
| 5 | Rotated QR（web Refresh QR） | ✅ | ✅ | Error：token rotated |
| 6 | Logout | ✅ | ✅ | Refresh reuse → 401 |
| 7 | History pull refresh | ✅ | ✅ | 最新 events，顯示 location |
| 8 | Wrong password | ✅ | — | 明確錯誤提示 |
| 9 | API offline | ✅ | — | Login/scan 顯示錯誤訊息 |

測試裝置：
- [ ] Android 實體裝置（Wi-Fi → API host）
- [ ] iOS 實體裝置（如適用）
- [ ] Optional：Expo Go on same LAN

#### 安全檢查
- [ ] Mobile bundle 無 API secrets（僅公開 API URL）
- [ ] Token 儲存在 `expo-secure-store`，非 AsyncStorage
- [ ] Logout 於 server-side 撤銷 refresh token
- [ ] Scan 需 admin JWT（學生無法登入）

#### 發布後
- [ ] 監控 API logs 是否有 scan 400/401 激增
- [ ] 確認 `refresh_tokens` table 大小穩定（login/logout 會 purge）
- [ ] 更新 `MOBILE-SPRINT.md` Phase 3/4 狀態

#### 快速 dev smoke test

```bash
# Terminal 1 — repo root
docker compose up -d db

# Terminal 2
cd apps/api && python -m uvicorn app.main:app --reload

# Terminal 3
cd apps/mobile && cp .env.example .env
# 編輯 EXPO_PUBLIC_API_URL 為 LAN IP
npx expo start
```

登入帳密見 `apps/api/seed.py`（執行 `python seed.py` 後）。**勿將預設密碼寫入公開文件。**

---

## 8. 發布記錄

發布內容、部署清單與驗證結果已搬去根目錄 [CHANGELOG.md](../CHANGELOG.md)（Keep a Changelog 格式；含 `main-279495c` 及之前各 release／更新記錄）。

---

## 9. 附錄

### 9.1 Location 照片（URL + admin 上傳）

Locations 仍只存 **image URL 字串**（資料庫不存圖檔）。Admin 在 Photos tab 選檔，系統把圖寫進 API 那台機的硬碟，再把網址填回欄位；Save 之後卡片／發票用這條網址把圖載下來。也可繼續貼外部 URL（例如舊的 `…/assets/…`）。

| 欄位 | 用途 |
| ------ | ------ |
| `icon_url` | 列表小圖；**發票左上角 logo** 也用這個 |
| `main_photo_url` | 封面 / hero image（沒有 icon 時發票才會拿它頂替） |
| `detail_photos` | Gallery array：`[{ "url", "caption", "sort_order" }]` |

**Admin 怎麼傳**

1. Location Management → 編輯／新增 → **Photos**。
2. Icon / Main photo / Detail 每一格按 **Upload**（或點虛線框、拖圖上去）選 JPEG / PNG / WebP / GIF。圖會置中顯示；按 **Preview** 或點圖會開大圖，不改已存的 URL。
3. 瀏覽器立刻 `POST /api/uploads`（需登入 admin；`multipart/form-data` 帶檔，不是 JSON base64）。
4. API 檢查副檔名與 magic bytes、大小上限（預設 5MB），寫入硬碟：  
   `{UPLOAD_DIR}/{yyyy}/{mm}/{uuid}.png`  
   - 本機跑 API：專案裡 `apps/api/uploads/`  
   - Docker／production：volume `uploads` → container `/data/uploads`
5. 回傳相對路徑 `/api/uploads/2026/09/{uuid}.png`，自動填進該格。IP／網域不寫死在資料庫。
6. 按 **Save**：既有 `POST`／`PATCH /api/locations` 把 URL 字串存進 `icon_url` / `main_photo_url` / `detail_photos`。  
   新建中心也可以先上傳再 Save（上傳不需要 location id）。

**顯示／發票怎麼讀**

- 瀏覽器 `<img src>` 與發票列印打 `GET /api/uploads/{key}`（**不必** Bearer；檔名是 UUID，無法枚舉）。
- 本機 Vite（5173）與 API 不同 origin 時，前端 `resolveMediaUrl()` 會補上 `VITE_ATTENDANCE_API_URL` 的 host。
- 生產 Caddy 已把 `/api/*` 轉去 API，相對路徑即可。
- 發票 logo = 該 invoice 所屬中心的 `icon_url`，沒有才用 `main_photo_url`。沒圖就不印 logo 格。
- 列表卡片封面先用 `main_photo_url`。這條網址載入失敗時改顯示 `icon_url`，兩邊都失敗才顯示地圖針。封面已經是 icon 時，不再在名稱旁重複小圖。

**限制**：不上 S3/R2。換圖不刪舊檔。Production 必須掛 `uploads` volume，否則下次佈署圖會消失。

**Migration note**：Legacy single `photo_url` 於 migration `007` 遷移到 `main_photo_url`。

### 9.2 Location 私人月份附件

Superadmin 在 Location Management → **Attachments** 上傳圖片，按 `YYYY-MM` 歸檔。每個月最多 `ATTACHMENTS_PER_MONTH`（預設 2）張。可選月份（香港日曆）係**去年 1 月至今年 12 月，再加明年 1 月**（25 個月）。更早的月份在列出或上傳時清掉（列同檔案一齊刪）。`GET/POST /api/locations/{id}/attachments` 只限 superadmin。

---

## 10. 資料庫

### 10.1 設計決策

#### 已確認的決定（Decisions Log）

| # | 決定 | 結果 |
| --- | --- | --- |
| 1 | units 多型拆表（CTI） | ✅ 核心 `units` + `student_profiles` / `staff_profiles` 子表 |
| 2 | 監護人 guardians | ✅ 不建表 → `student_profiles.guardians` JSON 陣列 |
| 3 | grade_class | ✅ 留在 `student_profiles`（不建 groups 表） |
| 4 | 假期／請假／班級部門／授權裝置 | ✅ **全部不要**（holidays / leave_requests / groups / devices） |
| 5 | 緊急聯絡人 emergency_contact | ✅ **放 `units` 共用**（學生＋員工都用） |
| 6 | 通知記錄 notifications | ✅ **要**（自動通知家長＋留存發送記錄） |
| 7 | 考勤彙總 attendance_summaries | ✅ **要**（每日一行，含 slot 與小時） |
| 8 | 員工薪資／OT | ✅ `staff_profiles` 薪資率＋`attendance_summaries` slots＋`payroll_records` 快照與計算 |
| 9 | 未來 device/goods | ✅ 預留 `device_profiles` / `goods_profiles` 子表 |
| 10 | 個人資料欄位搬移至 profiles | ✅ 已執行（2026-07-28，`f8e65b7cf82b` + `033`）：`gender`/`date_of_birth` 入 profiles；lifecycle 日期 `start_date`/`exit_date` 與共用聯絡欄位留 `units` |
| 11 | 出勤邏輯保留在 units | ✅ 保留（見下方「出勤邏輯架構決定」） |
| 12 | `status` enum 拆分 | 🔄 **可選**（見下方「status enum 拆分」） |
| 13 | 課程資料 SPU/SKU/Enrollment | ✅ `course_spus`/`course_skus`/`course_enrollments`（034）— 見 §1.9 |
| 14 | 學費發票（與 Vuexy `/apps/invoice` 無關） | ✅ `tuition_invoices`/`tuition_invoice_lines`（036）— 見 §1.10 |
| 15 | 堂費改一次性收費 | ✅ `course_enrollments.purchased_quantity`（038；後由 #20 取代） |
| 16 | 發票編號與列印 | ✅ `invoice_no`/`issued_at`（039）＋每中心系列 `invoice_counters`＋`location_id`（f5d44789754d）；唯一鍵 `(location_id, invoice_no)`；派號用獨立 session `UPDATE…RETURNING` 原子遞增並跳過手打已佔用號碼 |
| 17 | SKU 指派教師＋學生個別價 | ✅ `course_skus.staff_id`（040）、`course_enrollments.unit_price`（041） |
| 18 | 手動發票 | ✅ `kind`/`manual_student_name`、`unit_id` 可空、`lines.month_label`（71296d8b9d7f） |
| 19 | 堂費購買記錄 | ✅ `enrollment_purchases`（7d340d0ce7de）— 每次購買一列；`billed_invoice_line_id IS NULL` = 未出單；作廢發票即時清連結釋放購買 |
| 20 | 堂費單一來源 | ✅ drop `course_enrollments.purchased_quantity`（c3e7a95b2d10） |
| 21 | 學費收條 | ✅ `tuition_receipts`/`tuition_receipt_invoices`（a7f3c1e8d4b2）＋`adjustments` JSON（c9d2e4f1a8b3）；`(location_id, receipt_no)` 唯一；編號手打 |
| 22 | Credit note 退款抬頭 | ✅ `payable_to_name`/`payee_name`（d4b8e2a1c7f0）；負數發票走獨立 Credit Notes 頁 |
| 23 | Inventory 模組入本 repo | ✅ **推翻** 2026-09-04「ERP 唔喺度做」決定（~~#F1~~，2026-10-27）— 全部新表（042–048），`INVENTORY_ENABLED` runtime flag 把關 — 見 §1.14 |

#### 其他設計規則（§1.x 未覆蓋嘅細節）

- SPU/SKU 刪除採 `RESTRICT`：避免誤刪仍有 SKU／報名的上層資料。
- 發票編號：`invoice_counters` 每 `location_id` 一列；`void` 後復活嘅發票清空 `invoice_no`/`issued_at`，再 Issue 派新號；編號預設佔住，Remove cancelled invoice／voided receipt 先可以重用。
- 員工更表：更掛 staff **unit** 唔係 `users`（users 同 units 冇關聯）；`end_time > start_time` 由 API 422 把關（過夜更延後）；刪分店被已有更擋住（RESTRICT），刪員工連更一齊刪（CASCADE）。申請同正式更分開（`shift_requests` → approve 先複製入 `shifts`）；`shift_pin_hash` 只存 6 位 PIN 哈希。
- Inventory：全部新表；庫存 FK 指 `inventory_warehouses`／`users`，可選 `inventory_warehouses.location_id` → `locations`，`customers.student_unit_id` → `units`；派號用獨立 `inventory_counters`（倉庫 code）；`INVENTORY_ENABLED` 關時表仍在但 `/api/inventory/*` 全部 404 — 見 §1.14。

#### 概念釐清（事件 vs 彙總 vs 稽核）

| 資料表 | 記錄內容 | 比喻 |
| --- | --- | --- |
| `attendance_events` | 每次個別打卡記錄 | 銀行交易明細（每一筆都永久保留，不能改，只能作廢） |
| `attendance_summaries` | 預計算的日／月彙總 | 月結單 |
| `payroll_records` | 薪資計算結果快照 | 工資單 |
| `audit_logs` | 哪位管理員改了哪筆資料 | 監視器錄影 |

**Generate 與瀏覽分離**：列表與 overview 直接讀 `attendance_summaries`；`POST .../generate` 僅從 `attendance_events` 重算**選中月份**並 upsert。Seed 可直寫彙總而無打卡事件 — 見 §1.13。

#### 出勤邏輯架構決定（2026-07-27）

`attendance_*` FK 與 `attendance_status`／`qr_token_version`／`last_event_*` 等欄位**保留喺 `units`**，唔搬去 profiles：搬去會做成 polymorphic FK 噩夢（兩張出勤表／union table 都唔值得），`_next_event_type()` 每次掃碼都要直接讀呢啲欄位。代價係 device/goods 類型會有空嘅出勤欄位——supertype 表嘅正常 trade-off。配套：`ATTENDANCE_ELIGIBLE_TYPES = {"staff","student"}` + `ensure_attendance_eligible()` 白名單（掃碼／補登／QR 發放都過呢關，#M19）。未來新增需出勤嘅 unit_type 只需加入白名單。

#### `status` enum 拆分（可選）

`UnitStatus` 混合學生同員工狀態（`graduated` 僅學生、`terminated` 僅員工）。**決定：可選，唔急**——`status` 係業務狀態留喺 `units`；拆分只係 schema 層防呆，現時無功能錯誤。

#### Migration 狀態

目前 Alembic head：**072**（072 `shift_templates.location_id` 可空，空白表示每個 Team 共用；071 `staff_approvers`、`timesheet_entry_approvers`、`timesheet_events`、`job_settings` 及 HR 欄位；070 `tuition_invoices.source_invoice_id`；069 `tuition_invoices.annual_return_deadline`；068 `job_list_items.can_supervise`、`timesheet_entries.entered_by_user_id`；067 `student_profiles.entity_category`／`stock_code`；066 Job Management 工時 `timesheet_entries`；065 Job Management `jobs`；064 `users.staff_unit_id`、`staff_profiles.audit_grade_id`／`default_approver_id`；063 Job Management 下拉選項 `job_list_items`，見 §10.4；062 學費草稿唯一鍵加上 Team，CPA 可按服務 Team 分開；061 申請更和正式更可記一個已存在的客戶；060 line item 編號改回每個 Team 各自唯一，並去掉複製時加上的 Team 字尾；059 為上課日 `{}` 改回 `[]`；058 為 Team 指派、服務／Job／更表模板按 Team 分開；057 為 `invoice_job_options`；056 為發票／收條 `currency`、發票 `top_notes`、薪資 `commission_other`；055 為 inventory 庫存異動 `effective_date`；054 為 inventory 品牌＋兩層分類；053 為 inventory 產品 SPU；052 為 inventory 倉庫脫鉤；051 為 item `barcode`＋`other_cost`；050 為 `can_take_attendance`＋`recorded_by_unit_id`）。Migration 編號從 013 跳到 025（分支開發合併）；032 做咗 `products` → `units` 重新命名（部分 legacy constraint/index 名未清理，見 §5 #M21）；`f8e65b7cf82b`/`033` 對齊 profile 欄位；042–049 為 Inventory 模組（049 加商品副圖；042 前序 `g2a5b8c1d3e4`＝每生每期一張未出草稿發票）。完整鏈見 `apps/api/alembic/versions/`；milestone：users/tokens 強化 → units 欄位 → `business_hours` JSON → 多型重構 → 核心三表 → `voided_at` → `audit_logs` → slot 薪資（026）→ product→unit（032–033）→ 課程（034–035）→ 學費發票（036–039）→ 每中心編號／堂費購買（f5d44789754d／7d340d0ce7de）→ 堂數單一來源（c3e7a95b2d10）→ 收條／credit note 抬頭（a7f3c1e8d4b2–d4b8e2a1c7f0）→ 更表／自助報更（f2a6c8d0b4e1／b7c1e9a4d2f6）→ 在讀唯一（a4e8c1d9b6f2）→ 分成快照（b9e4d2a7c1f5／d1f6b3e8a9c2）→ 補單索引（g2a5b8c1d3e4）→ Inventory（042–048）→ 商品副圖（049）→ staff 掃碼權限（050）→ 商品 barcode／other_cost（051）→ 倉庫脫鉤（052）→ 產品 SPU（053）→ 品牌／子分類（054）→ 庫存異動 effective_date（055）→ 發票幣種／Remark 1／分成多幣種（056）→ 發票 JOB 清單（057）→ Team 指派與按 Team 分開（058）→ 上課日 `[]`（059）→ line item 編號每 Team 唯一（060）→ 更表客戶（061）→ 學費草稿按 Team（062）→ Job Management（063–066）。

### 10.2 核心 ER 圖

```mermaid
erDiagram
    users {
        uuid id PK
        string username "使用者名稱"
        string email
        string hashed_password
        string full_name
        string role "user / admin / superadmin"
        boolean is_active
        boolean is_hr_reviewer "(071)"
        boolean hr_can_review_own "(071)"
        datetime last_login_at
        datetime created_at
        datetime updated_at
    }

    refresh_tokens {
        string jti PK
        uuid user_id FK
        string ip_address
        datetime expires_at
        datetime created_at
    }

    units {
        uuid id PK
        string code "唯一編碼"
        string full_name "名稱"
        string english_name "英文名"
        string unit_type "staff / student / device / goods"
        boolean is_active
        string status "active / inactive / graduated / terminated / suspended"
        string attendance_status "checked_in / checked_out"
        int qr_token_version
        uuid registered_location_id FK
        string photo_url
        string phone "電話"
        string address "地址"
        string email "電子郵件"
        string emergency_contact_name "緊急聯絡人"
        string emergency_contact_phone "緊急聯絡人電話"
        date start_date "入學/到職日期"
        date exit_date "退學/離職日期"
        boolean whatsapp_enabled
        string remarks
        datetime last_event_at
        string last_event_location
        uuid last_event_location_id FK
        datetime created_at
        datetime updated_at
    }

    student_profiles {
        string gender "性別"
        date date_of_birth "出生日期"
        uuid id PK, FK
        string school_name
        string grade_class
        string entity_category "pie / non_pie, CPA"
        string stock_code "HKEX, CPA"
        string student_id
        json guardians
        string academic_notes
    }

    staff_profiles {
        uuid id PK, FK
        string gender "性別"
        date date_of_birth "出生日期"
        string employee_id
        string employment_type "part_time / full_time"
        string department
        string position
        string salary_grade
        string pay_type "hourly / monthly"
        numeric hourly_rate
        numeric monthly_salary
        numeric ot_multiplier "預設 1.5"
        numeric commission_rate "發票分成比例 0-100 NULL=無"
        string shift_pin_hash "自助報更 PIN 哈希"
        datetime shift_pin_set_at
        boolean can_take_attendance "可用 app 掃碼打卡"
        boolean requires_timesheet "須交每週工時 (071)"
        string work_schedule
        uuid supervisor_id FK
        string employment_notes
    }

    locations {
        uuid id PK
        string code
        string name_zh
        string name_en
        string location_type
        string region
        json business_hours
        string icon_url
        string main_photo_url
        json detail_photos
        string address
        string contact_person
        string phone
        string email
        string notes
        json details
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    unit_scan_locations {
        uuid unit_id PK, FK
        uuid location_id PK, FK
    }

    attendance_events {
        uuid id PK
        uuid unit_id FK
        string event_type "check_in / check_out"
        string source "scan / manual / auto_checkout"
        datetime recorded_at
        datetime created_at
        string qr_jti
        uuid location_id FK
        uuid recorded_by_user_id FK
        uuid recorded_by_unit_id FK "員工掃碼者 unit"
        string client_device_id
        string location
        string notes
        datetime voided_at
    }

    notifications {
        uuid id PK
        uuid user_id FK
        uuid unit_id FK
        string title
        string message
        string notification_type
        string priority "low / medium / high / urgent"
        boolean is_read
        datetime read_at
        string action_url
        json extra_data
        datetime expires_at
        datetime created_at
    }

    attendance_summaries {
        uuid id PK
        uuid unit_id FK
        uuid location_id FK
        date summary_date
        datetime first_check_in
        datetime last_check_out
        int total_work_minutes
        int total_overtime_minutes
        boolean is_complete
        boolean is_holiday
        boolean is_weekend
        int regular_slots "x0.25h"
        int ot_slots "x0.25h"
        numeric regular_hours
        numeric overtime_hours
        numeric holiday_hours
        string attendance_notes
        string calculation_method
        datetime created_at
        datetime updated_at
    }

    payroll_records {
        uuid id PK
        uuid unit_id FK
        date payroll_period_start
        date payroll_period_end
        numeric total_regular_hours
        numeric total_overtime_hours
        numeric total_holiday_hours
        int total_work_days
        int total_leave_days
        int regular_slots "快照"
        int ot_slots "快照"
        numeric hourly_rate_snapshot
        numeric ot_multiplier_snapshot
        numeric base_salary
        numeric overtime_pay
        numeric holiday_pay
        numeric allowance
        numeric deduction
        numeric bonus
        numeric gross_pay
        numeric net_pay
        string status "draft / calculated / approved / paid / cancelled"
        datetime calculation_date
        datetime approval_date
        datetime payment_date
        string payroll_notes
        string calculation_method
        uuid approved_by_user_id FK
        datetime created_at
        datetime updated_at
        numeric adjustment_1
        numeric adjustment_2
        string adjustment_1_remark
        string adjustment_2_remark
        numeric commission_pay "發票分成（只計 HKD）"
        json commission_other "非 HKD 分成 [{currency, base_total, amount, count}] (056)"
        numeric commission_rate_snapshot "分成比例快照"
    }

    audit_logs {
        uuid id PK
        uuid user_id FK
        string action "CREATE / UPDATE / DELETE / LOGIN / ..."
        string table_name
        uuid record_id
        json old_values
        json new_values
        string description
        string ip_address
        string user_agent
        string session_id
        string request_id
        boolean batch_operation
        datetime created_at
    }

    course_spus {
        uuid id PK
        uuid location_id FK "每個 Team 一份"
        string code "同一 Team 內唯一"
        string name_zh
        string name_en
        string subject
        text description
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    course_skus {
        uuid id PK
        uuid spu_id FK
        string code "唯一場次編碼"
        string name_zh
        string name_en
        string level
        string schedule_note
        uuid location_id FK
        int capacity
        numeric price
        string billing_unit "monthly / yearly / per_session"
        json meeting_weekdays "monday–sunday；僅供課表顯示"
        uuid staff_id FK "負責教師 unit（可空）"
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    course_enrollments {
        uuid id PK
        uuid unit_id FK
        uuid sku_id FK
        string status "active / completed / cancelled"
        date enrolled_at
        date start_date
        date end_date
        numeric unit_price "學生個別價 override"
        text notes
        datetime created_at
        datetime updated_at
    }

    tuition_invoices {
        uuid id PK
        uuid unit_id FK "manual 可空"
        uuid location_id FK "編號系列＋列印抬頭"
        string kind "tuition / manual"
        string manual_student_name "walk-in 姓名"
        string invoice_no "每中心系列；aqua 1–999999，cpa 至 2147483647"
        datetime issued_at
        date period_start
        date period_end
        string status "draft / issued / paid / void"
        string payable_to_name "credit note 支票抬頭"
        string payee_name "credit note 收款人"
        uuid tutor_unit_id FK "Tutor 分成對象（可空）"
        string staff_name "開單人（佣金用，唔印喺發票）"
        numeric total
        string currency "HKD/USD/CNY/EUR/GBP/SGD/JPY, default HKD (056)"
        text top_notes "Remark 1 (056)"
        text notes "Remark 2"
        date annual_return_deadline "ABC 周年申報截止日，可空 (069)"
        uuid source_invoice_id FK "Credit note 連回的原發票，可空 (070)"
        datetime created_at
        datetime updated_at
    }

    invoice_job_options {
        uuid id PK
        uuid location_id FK "每個 Team 一份"
        string name "同一 Team 內不重複"
        datetime created_at
    }

    tuition_invoice_lines {
        uuid id PK
        uuid invoice_id FK
        uuid enrollment_id FK
        uuid sku_id FK
        string sku_code
        string name_zh
        string staff_name "快照班次負責老師"
        string month_label "Aqua 月份標籤；CPA 存 JOB 名稱"
        string billing_unit
        numeric unit_price
        numeric quantity
        numeric amount
        datetime created_at
    }

    enrollment_purchases {
        uuid id PK
        uuid enrollment_id FK
        int purchased_quantity "購買堂數"
        numeric unit_price "可空＝出單時先定價（私補）"
        date purchased_at
        uuid billed_invoice_line_id FK "出單後連結"
        text notes
        datetime created_at
    }

    invoice_counters {
        int id PK
        uuid location_id FK "每中心一條系列"
        int next_no
    }

    tuition_receipts {
        uuid id PK
        uuid location_id FK
        uuid unit_id FK "可空"
        string payer_name "walk-in 付款人"
        string paid_by "收款職員"
        string receipt_no
        date receipt_date
        numeric amount "發票合計＋adjustments"
        string currency "同發票幣種, default HKD (056)"
        string status "posted / void"
        json adjustments "額外加減行"
        text description
        datetime created_at
        datetime updated_at
    }

    tuition_receipt_invoices {
        uuid id PK
        uuid receipt_id FK
        uuid invoice_id FK
        numeric amount "該張發票結算金額"
        boolean is_posted
    }

    users ||--o{ refresh_tokens : has
    users ||--o{ notifications : receives
    users ||--o{ attendance_events : "records (recorded_by_user_id)"
    users ||--o{ audit_logs : performs
    users ||--o{ payroll_records : "approves (approved_by_user_id)"
    units ||--o| student_profiles : "has (1:1)"
    units ||--o| staff_profiles : "has (1:1)"
    units ||--o{ attendance_events : generates
    units ||--o{ attendance_events : "scans (recorded_by_unit_id)"
    units ||--o{ attendance_summaries : aggregates
    units ||--o{ payroll_records : receives
    units ||--o{ unit_scan_locations : "allowed at"
    units ||--o{ notifications : triggers
    locations ||--o{ units : "registered_location_id"
    locations ||--o{ units : "last_event_location_id"
    locations ||--o{ unit_scan_locations : "hosts scans"
    locations ||--o{ attendance_events : "where occurred"
    locations ||--o{ attendance_summaries : "where summarized"
    units ||--o{ staff_profiles : "supervises (supervisor_id)"
    course_spus ||--o{ course_skus : "has"
    units ||--o{ course_skus : "tutor (staff_id)"
    locations ||--o{ course_skus : "hosts"
    course_skus ||--o{ course_enrollments : "enrolled"
    units ||--o{ course_enrollments : "enrolls"
    units ||--o{ tuition_invoices : "billed"
    units ||--o{ tuition_invoices : "tutors (tutor_unit_id)"
    locations ||--o{ tuition_invoices : "issued at"
    locations ||--o{ invoice_counters : "number series"
    tuition_invoices ||--o{ tuition_invoices : "credit note from"
    tuition_invoices ||--o{ tuition_invoice_lines : "has"
    course_enrollments ||--o{ tuition_invoice_lines : "source"
    course_skus ||--o{ tuition_invoice_lines : "source"
    course_enrollments ||--o{ enrollment_purchases : "purchases"
    tuition_invoice_lines ||--o{ enrollment_purchases : "bills"
    tuition_receipts ||--o{ tuition_receipt_invoices : "settles"
    tuition_invoices ||--o{ tuition_receipt_invoices : "paid by"
```

### 10.3 Inventory ER 圖（042–055）

Inventory 相關表全部新增（042–054；055 為 `inventory_movements.effective_date`），與學費／課程 schema 分開。庫存數量同單據指 `inventory_warehouses`；倉庫可以可選掛住打卡中心 `locations`。`customers` 先至指 `units`。唔指向 `course_*`／`tuition_*`／`attendance_*`。`INVENTORY_ENABLED` 關時表仍然喺 DB 度，只係 API 全部 404。

```mermaid
erDiagram
    users {
        uuid id PK
    }

    locations {
        uuid id PK
    }

    units {
        uuid id PK
    }

    inventory_warehouses {
        uuid id PK
        string code "unique, doc numbers"
        string name_zh
        string name_en
        string address
        string phone
        uuid location_id FK "optional centre, SET NULL"
        boolean is_active
        datetime created_at
    }

    inventory_brands {
        uuid id PK
        string name_zh
        string name_en
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    inventory_categories {
        uuid id PK
        uuid parent_id FK "self, nullable, indexed (054)"
        string name_zh
        string name_en
        boolean is_active
        datetime created_at
    }

    inventory_products {
        uuid id PK
        string code "unique (053)"
        string name_zh
        string name_en
        uuid category_id FK
        uuid brand_id FK "nullable, indexed (054)"
        string unit_of_measure
        string image_url
        json options "dict[str, list[str]]"
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    inventory_items {
        uuid id PK
        string sku_code "unique"
        string name_zh
        string name_en
        uuid category_id FK
        uuid product_id FK "nullable, indexed (053)"
        uuid brand_id FK "nullable, indexed (054)"
        json variant_attrs "dict[str, str] (053)"
        string unit_of_measure
        string barcode "indexed, not unique (051)"
        numeric cost_price
        numeric other_cost "(051)"
        numeric sale_price
        int reorder_level
        numeric avg_cost
        string image_url "main image"
        json sub_image_urls "up to 2 sub images (049)"
        boolean is_active
        datetime created_at
    }

    inventory_stocks {
        uuid id PK
        uuid item_id FK "uq(item_id, warehouse_id)"
        uuid warehouse_id FK
        int quantity
        int reserved
        datetime updated_at
    }

    inventory_movements {
        uuid id PK
        uuid item_id FK
        uuid warehouse_id FK
        string type "in / out / adjust / transfer_in / transfer_out"
        int quantity_delta
        int balance_after
        string reason
        string reason_code
        numeric unit_cost
        string reference "unique"
        uuid created_by FK
        date effective_date "nullable, indexed (055); NULL = created_at date"
        datetime created_at
    }

    inventory_stocktakes {
        uuid id PK
        uuid warehouse_id FK
        string status "draft / applied / cancelled"
        string note
        uuid created_by FK
        datetime created_at
        datetime applied_at
    }

    inventory_stocktake_lines {
        uuid id PK
        uuid stocktake_id FK "uq(stocktake_id, item_id); CASCADE"
        uuid item_id FK
        int system_qty
        int counted_qty
    }

    inventory_counters {
        int id PK
        uuid warehouse_id FK "uq(warehouse_id, doc_type); CASCADE"
        string doc_type "PO / GRN / PRT / SO / PF / DO / SI / SR / SCN"
        int next_no
    }

    suppliers {
        uuid id PK
        string code "unique"
        string name_zh
        string name_en
        string payment_terms
        boolean is_active
        datetime created_at
    }

    purchase_orders {
        uuid id PK
        string po_no "unique"
        uuid supplier_id FK
        uuid warehouse_id FK
        date order_date
        date expected_date
        string status "draft / ordered / partial / received / cancelled"
        numeric discount_amount
        numeric total
        uuid created_by FK
        datetime created_at
    }

    purchase_order_lines {
        uuid id PK
        uuid po_id FK "CASCADE"
        uuid item_id FK
        string sku_code
        int ordered_qty
        int received_qty
        numeric unit_cost
        numeric amount
    }

    goods_receipts {
        uuid id PK
        string grn_no "unique"
        uuid po_id FK "nullable, SET NULL"
        uuid supplier_id FK
        uuid warehouse_id FK
        date receipt_date
        string status "draft / confirmed / void"
        uuid created_by FK
        datetime created_at
    }

    goods_receipt_lines {
        uuid id PK
        uuid grn_id FK "CASCADE"
        uuid po_line_id FK "nullable, SET NULL"
        uuid item_id FK
        int qty
        numeric unit_cost
    }

    purchase_returns {
        uuid id PK
        string prt_no "unique"
        uuid supplier_id FK
        uuid warehouse_id FK
        uuid grn_id FK "nullable, SET NULL"
        date return_date
        string status "draft / confirmed / void"
        uuid created_by FK
        datetime created_at
    }

    purchase_return_lines {
        uuid id PK
        uuid prt_id FK "CASCADE"
        uuid item_id FK
        int qty
        numeric unit_cost
    }

    customers {
        uuid id PK
        string code "unique"
        string name_zh
        string type "individual / company"
        uuid student_unit_id FK "nullable unique, SET NULL"
        boolean is_active
        datetime created_at
    }

    sales_orders {
        uuid id PK
        string so_no "unique"
        uuid customer_id FK
        uuid warehouse_id FK
        date order_date
        string status "draft / confirmed / partial / fulfilled / cancelled"
        numeric discount_amount
        numeric total
        string pf_no "proforma, nullable unique"
        datetime pf_issued_at
        date pf_valid_until
        uuid created_by FK
        datetime created_at
    }

    sales_order_lines {
        uuid id PK
        uuid so_id FK "CASCADE"
        uuid item_id FK
        string sku_code
        int qty
        int invoiced_qty
        numeric unit_price
        numeric amount
    }

    delivery_orders {
        uuid id PK
        string do_no "unique"
        uuid invoice_id FK "child of invoice"
        uuid so_id FK
        uuid customer_id FK
        uuid warehouse_id FK
        date delivery_date
        string status "draft / confirmed / void"
        uuid created_by FK
        datetime created_at
    }

    delivery_order_lines {
        uuid id PK
        uuid do_id FK "CASCADE"
        uuid invoice_line_id FK
        uuid item_id FK
        int qty
    }

    inventory_invoices {
        uuid id PK
        string invoice_no "nullable unique"
        uuid so_id FK
        uuid customer_id FK
        uuid warehouse_id FK
        date issue_date
        datetime issued_at
        string status "draft / issued / void"
        numeric discount_amount
        numeric total
        uuid created_by FK
        datetime created_at
    }

    inventory_invoice_lines {
        uuid id PK
        uuid invoice_id FK "CASCADE"
        uuid so_line_id FK
        uuid item_id FK
        string sku_code
        int qty
        int delivered_qty
        int credited_qty
        numeric unit_price
        numeric amount
    }

    inventory_receipts {
        uuid id PK
        string receipt_no "unique"
        uuid invoice_id FK
        uuid customer_id FK
        uuid warehouse_id FK
        numeric amount
        string paid_by "cash / cheque / bank_transfer / card / other"
        string reference_no
        date receipt_date
        string status "posted / void"
        uuid created_by FK
        datetime created_at
    }

    inventory_credit_notes {
        uuid id PK
        string scn_no "unique"
        uuid invoice_id FK
        uuid customer_id FK
        uuid warehouse_id FK
        date credit_date
        text reason
        string status "draft / confirmed / void"
        numeric total
        uuid created_by FK
        datetime created_at
    }

    inventory_credit_note_lines {
        uuid id PK
        uuid scn_id FK "CASCADE"
        uuid invoice_line_id FK
        uuid item_id FK
        int qty
        numeric unit_amount
        numeric amount
        boolean restock
    }

    users ||--o{ inventory_movements : "creates (created_by)"
    users ||--o{ inventory_stocktakes : "creates (created_by)"
    users ||--o{ purchase_orders : "creates (created_by)"
    users ||--o{ goods_receipts : "creates (created_by)"
    users ||--o{ purchase_returns : "creates (created_by)"
    users ||--o{ sales_orders : "creates (created_by)"
    users ||--o{ delivery_orders : "creates (created_by)"
    users ||--o{ inventory_invoices : "creates (created_by)"
    users ||--o{ inventory_receipts : "creates (created_by)"
    users ||--o{ inventory_credit_notes : "creates (created_by)"
    locations ||--o{ inventory_warehouses : "optional centre"
    inventory_warehouses ||--o{ inventory_stocks : "stocked at"
    inventory_warehouses ||--o{ inventory_movements : "moved at"
    inventory_warehouses ||--o{ inventory_stocktakes : "counted at"
    inventory_warehouses ||--o{ inventory_counters : "number series"
    inventory_warehouses ||--o{ purchase_orders : "orders at"
    inventory_warehouses ||--o{ goods_receipts : "receives at"
    inventory_warehouses ||--o{ purchase_returns : "returns at"
    inventory_warehouses ||--o{ sales_orders : "sells at"
    inventory_warehouses ||--o{ delivery_orders : "delivers at"
    inventory_warehouses ||--o{ inventory_invoices : "issued at"
    inventory_warehouses ||--o{ inventory_receipts : "received at"
    inventory_warehouses ||--o{ inventory_credit_notes : "issued at"
    units ||--o| customers : "links (student_unit_id)"
    inventory_categories ||--o{ inventory_items : "groups"
    inventory_categories ||--o{ inventory_products : "groups"
    inventory_categories ||--o{ inventory_categories : "has sub-categories"
    inventory_brands ||--o{ inventory_items : "brands"
    inventory_brands ||--o{ inventory_products : "brands"
    inventory_products ||--o{ inventory_items : "has SKUs"
    inventory_items ||--o{ inventory_stocks : "on-hand"
    inventory_items ||--o{ inventory_movements : "moved"
    inventory_items ||--o{ inventory_stocktake_lines : "counted in"
    inventory_stocktakes ||--o{ inventory_stocktake_lines : "has"
    suppliers ||--o{ purchase_orders : "sells to"
    suppliers ||--o{ goods_receipts : "supplies"
    suppliers ||--o{ purchase_returns : "returned to"
    purchase_orders ||--o{ purchase_order_lines : "has"
    purchase_orders ||--o{ goods_receipts : "received as"
    purchase_order_lines ||--o{ goods_receipt_lines : "received in"
    goods_receipts ||--o{ goods_receipt_lines : "has"
    goods_receipts ||--o{ purchase_returns : "returned as"
    purchase_returns ||--o{ purchase_return_lines : "has"
    customers ||--o{ sales_orders : "orders"
    customers ||--o{ delivery_orders : "delivered to"
    customers ||--o{ inventory_invoices : "billed"
    customers ||--o{ inventory_receipts : "pays"
    customers ||--o{ inventory_credit_notes : "credited"
    sales_orders ||--o{ sales_order_lines : "has"
    sales_orders ||--o{ inventory_invoices : "invoiced as"
    sales_orders ||--o{ delivery_orders : "delivered as"
    sales_order_lines ||--o{ inventory_invoice_lines : "billed in"
    inventory_invoices ||--o{ inventory_invoice_lines : "has"
    inventory_invoices ||--o{ delivery_orders : "delivered by (child doc)"
    inventory_invoices ||--o{ inventory_receipts : "settled by"
    inventory_invoices ||--o{ inventory_credit_notes : "credited by"
    inventory_invoice_lines ||--o{ delivery_order_lines : "delivered in"
    inventory_invoice_lines ||--o{ inventory_credit_note_lines : "credited in"
    delivery_orders ||--o{ delivery_order_lines : "has"
    inventory_credit_notes ||--o{ inventory_credit_note_lines : "has"
    inventory_items ||--o{ purchase_order_lines : "ordered"
    inventory_items ||--o{ goods_receipt_lines : "received"
    inventory_items ||--o{ purchase_return_lines : "returned"
    inventory_items ||--o{ sales_order_lines : "sold"
    inventory_items ||--o{ delivery_order_lines : "delivered"
    inventory_items ||--o{ inventory_invoice_lines : "billed"
    inventory_items ||--o{ inventory_credit_note_lines : "credited"
```

> **備註**：`device_profiles` 與 `goods_profiles` 為未來擴充表，此處省略。Inventory 相關表見 §10.3，Job Management 見 §10.4。完整 migration 歷史見 `apps/api/alembic/versions/` 同 §10.1（目前 head **072**）。

### 10.4 Job Management ER 圖（063–）

給 CPA 和 CCTH（§1.16）。`job_list_items` 一張表放所有下拉選項，用 `list_key` 分開；活動（`activity`）用 `parent_id` 指向所屬類別（`category`）。有 `system_key` 的列是內置項目，規則及報表靠它找，只可改名。`jobs` 一行一個審計項目，屬於一位 Client（`units`，student）及一個 Team（`locations`）；三個負責人都指 `units`（staff）。`users.staff_unit_id` 把登入帳號連到 Staff。`timesheet_entries`（066）一行是一位 Staff 在一日為一個 Job（收費）或一個活動（非收費）記的時數；審批人在提交時寫入 `timesheet_entry_approvers`（071；`approver_unit_id` 及 `default_approver_id` 保留第一位），`timesheet_events.entry_id` 不設外鍵，刪行後歷史仍在。合規警示由 API 計算不儲存。

```mermaid
erDiagram
    job_list_items {
        uuid id PK
        string list_key "grade/role/category/phase/location/hr_status/activity"
        string label "unique per list_key"
        string code "activity only, unique per list_key"
        string system_key "built-in, unique per list_key"
        uuid parent_id FK "activity -> category, RESTRICT"
        bool is_chargeable "category only"
        bool can_supervise "grade only, manages own team"
        int sort_order
        bool is_active
    }
    jobs {
        uuid id PK
        uuid location_id FK "Team, RESTRICT"
        uuid client_id FK "units (student), RESTRICT"
        string code "unique per location_id"
        string engagement
        string entity_category "pie/non_pie"
        string stock_code
        string year_end
        uuid partner_id FK "units (staff), SET NULL"
        uuid eqr_id FK "units (staff), SET NULL"
        uuid manager_id FK "units (staff), SET NULL"
        numeric budget_hours
        date report_date "archive deadline = +60d, computed"
        string status "active/closed"
        text notes
    }
    users {
        uuid id PK
        uuid staff_unit_id FK "units (staff), unique, SET NULL"
        bool is_hr_reviewer
        bool hr_can_review_own
    }
    staff_profiles {
        uuid id PK
        uuid audit_grade_id FK "job_list_items (grade), SET NULL"
        uuid default_approver_id FK "units (staff), SET NULL"
        bool requires_timesheet "default true"
    }
    staff_approvers {
        uuid staff_id PK, FK "staff_profiles, CASCADE"
        uuid approver_id PK, FK "units, CASCADE"
        int sort_order
    }
    timesheet_entry_approvers {
        uuid entry_id PK, FK "CASCADE"
        uuid approver_id PK, FK "units, CASCADE"
        int sort_order
    }
    timesheet_events {
        uuid id PK
        uuid entry_id "no FK, indexed"
        uuid staff_unit_id FK "units, CASCADE"
        date work_date
        string action
        uuid actor_user_id FK "users, SET NULL"
        string actor_name
        bool on_behalf
        bool self_review
        text note
        string summary
        json changes
        datetime created_at
    }
    job_settings {
        string key PK
        string value
    }
    timesheet_entries {
        uuid id PK
        uuid staff_unit_id FK "units (staff), RESTRICT"
        date work_date "index with staff_unit_id"
        uuid category_id FK "job_list_items, RESTRICT"
        uuid job_id FK "jobs, RESTRICT, chargeable only"
        uuid activity_id FK "job_list_items, RESTRICT, non-chargeable only"
        uuid role_id FK "job_list_items, RESTRICT"
        uuid phase_id FK "job_list_items, RESTRICT"
        uuid work_location_id FK "job_list_items, RESTRICT"
        uuid audit_grade_id FK "grade snapshot at save, RESTRICT"
        numeric normal_hours "4,1"
        numeric ot_hours "4,1"
        text description
        string status "draft/submitted/approved/queried"
        datetime submitted_at
        uuid approver_unit_id FK "units (staff), SET NULL, set on submit"
        uuid reviewed_by_user_id FK "users, SET NULL"
        datetime reviewed_at
        text review_note
        uuid hr_status_id FK "job_list_items (hr_status), RESTRICT"
        uuid entered_by_user_id FK "users, SET NULL, who typed the line"
        datetime first_submitted_at
        string reviewed_by_name
        uuid hr_reviewed_by_user_id FK "users, SET NULL"
        string hr_reviewed_by_name
        datetime hr_reviewed_at
        text hr_note
        string entered_by_name "only when on behalf"
        string edited_by_name
        string submitted_by_name
    }
    job_list_items ||--o{ job_list_items : "category has activities"
    jobs ||--o{ timesheet_entries : "chargeable hours"
    units ||--o{ timesheet_entries : "staff / approver"
    job_list_items ||--o{ timesheet_entries : "category / activity / role / phase"
    job_list_items ||--o{ staff_profiles : "grade"
    locations ||--o{ jobs : "runs"
    units ||--o{ jobs : "client / partner / EQR / manager"
    units ||--o| users : "login for staff"
    units ||--o{ staff_profiles : "default approver"
    staff_profiles ||--o{ staff_approvers : "approvers"
    timesheet_entries ||--o{ timesheet_entry_approvers : "approvers"
    units ||--o{ timesheet_events : "history"
```
