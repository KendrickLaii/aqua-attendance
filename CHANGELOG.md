# Changelog

本檔案以 [Keep a Changelog](https://keepachangelog.com/) 格式記錄發布內容。

## [Unreleased]

### 新增

- **設計提醒**：新增 `docs/DESIGN-GUIDE.md`，整理下次加功能、資料庫命名、模組邊界和怎樣組成完整 ERP 的做法。

- **列表篩選與搜尋**：User Management 可按辦公室登入和 Team 篩選，搜尋包括 email，列表顯示 Team。Staff Management 可搜 Employee ID，並篩選未設 Employee ID、未設 PIN、沒有登入帳號、辦公室登入已關。Client Management 可按 Entity Category 篩選。Approvals 可按 Team 和 Staff 篩選。All Timesheets 可按 Team 和 AFRC Compliance Check 篩選，匯出一併套用。Engagement Master 可按 Client 和 Entity Category 篩選。Audit Logs 搜尋改為全部分頁。QR Codes 改為分頁。Services 和 Courses 目錄可搜尋。
- **更表模板清單**：管理員 Shifts、Add shift、格仔一撳選單、Templates 對話框和員工 Request a shift 改為可搜尋的單欄清單。員工頁 Shift Schedule 可搜尋員工。Pending staff requests 可搜尋。
- **CCTH Dashboard**：關掉出勤頁時，Dashboard 改顯示工時和更表總覽，不再顯示簽到人數、Full Log 和 Day-end checkout。

- **共用更表模板**（Migration **072**）：`shift_templates.location_id` 可空。空白模板每個 Team 都看得到。只有 superadmin 可以新增、修改或刪除共用模板。
- **All Timesheets 刪除**：superadmin 可刪除一行工時。歷史仍保留。
- **CCTH 隱藏出勤與帳單頁**：`OFFICE_SCAN_BILLING_ENABLED=false` 時，側欄不顯示 QR Codes、Attendance Log、Summaries、Payroll、Services、Invoices、Credit Notes、Receipts。直接開這些網址會回到 Dashboard。
- **角色與職級篩選**：Approvals、All Timesheets、Summary Dashboard 可按 Role on Engagement 和 Firm Grade 篩選（`role_id`、`audit_grade_id`，匯出和列印一併套用）；N/A 角色包括沒有角色的行。HR Review 和 Staff Management 可按目前的 Firm Grade 篩選。User Management 可按角色或 HR reviewer 篩選（`GET /api/users?is_hr_reviewer=`）。Primary Approver 選單內可按 Team 和 Firm Grade 篩選。
- **員工頁 Job Management 導覽**：CPA 品牌且開啟 Job Management 時，`/staff/shifts` 左側（窄螢幕在上方）有 Job Management 和 Shift。內嵌 Policy Guide、Daily Timesheet、Summary Dashboard（`?view=`）。`TimesheetActor` 接受 Bearer staff token，以已連結帳號的一般員工身分處理，只限自己的工時及登記 Team 的 Job；未連結帳號回 403。
- **多位 Primary Approver，可跨 Team**（Migration **071**，§5 #M29）：Staff 可設多位審批人，任何一位批准即可。已停用或沒有有效登入的審批人在提交時略過；Job 的經理或合夥人不能審時改交 Primary Approver。跨 Team 審批人只看得到交給自己的行，不能代填。舊的單一審批人自動轉入。選人元件 `StaffPicker` 分 This team／Other teams，顯示 Team 和職級，Engagement 表單共用。
- **HR Review 頁**：`/attendance/job-management/hr-review`，每人每週一行，可批次或逐行覆核，列出未提交的人。只有開了 HR reviewer 的帳號和 superadmin 可用，開關只由 superadmin 設定。HR Query 必須寫原因，該行退回員工並要重新審批。預設不能覆核自己的工時，可按帳號開放，並在歷史標明。
- **工時歷史**：`timesheet_events` 記錄新增、修改、刪除、提交、審批、重開和 HR 覆核。操作人姓名另存，刪除帳號後仍在。
- **重開已批准工時**：`POST /api/timesheets/review/reopen`，必須寫原因，行退回員工並清除 HR 覆核。
- **匯出與列印**：All Timesheets 可匯出 Excel。Summary Dashboard 可列印或存 PDF，附 Excel F 部分聲明和四個簽署欄。公司名在 Reference Lists 由 superadmin 設定。
- **Daily Timesheet**：加 Approver 和 HR Review 欄、HR 退回原因，以及提示其他週仍有被退回的行。

### 變更

- **Login access enabled**：關掉後只停辦公室 Username + Password 登入。已連結的員工仍可用 PIN 登入、申請更表，以及在員工頁填工時。審批人仍要開著辦公室登入。
- **登入與員工文案**：辦公室登入、員工 PIN 登入、User Management、Staff Management、StaffPicker、Daily Timesheet、Policy Guide 和手機登入，改寫成辦公室登入與員工 PIN 分開。員工紀錄停用時，PIN 登入改回 Staff record is inactive。
- **AFRC Compliance Check**：沒有警示時，Status 是 Approved 而且 HR 是 Verified 才顯示 Pass，否則顯示 Pending。有警示時仍顯示警示。Daily Timesheet、Approvals、All Timesheets 和 Export Excel 都用這條規則。
- **CPA／CCTH 載入圖示**：預設分頁圖示改為 E。補習社在品牌載入後仍換成盈達。
- **員工 PIN 登入改用 Employee ID**：`APP_BRAND=cpa` 時 `POST /api/staff-shifts/login` 只接受 Employee ID（不分大小寫），Web 和手機 App 的欄位名稱同步更新。Employee ID 不分大小寫重複回 409，未填時不能產生 PIN（422）。Staff 列表加 Employee ID 欄，表單常駐提示並警告有 PIN 但未填的人，產生 PIN 時一併顯示 Employee ID。補習社仍用 Code。
- **HR 覆核權限**：移除 `PATCH /api/timesheets/review/{id}/hr`。Approvals 的 HR 欄改為只讀。Admin 不能修改 HR reviewer 帳號。
- **工時報表分頁**：`GET /api/timesheets/report` 每頁 100 行，合計涵蓋全部行，取代 1000 行上限。舊 `GET /review` 保留給未重新整理的分頁。
- **Staff 與登入帳號**：Job Management 網站的 Staff 表單改用 Create／Edit Staff 和 Team 字眼；Staff Management 加 Login account 欄，User Management 加 Linked staff 欄，兩頁各加一句說明。Firm Grade / Position 改名 Firm Grade，並提示該職級能否管理 Team。
- **工時顯示**：姓名後加英文名；日期時間用香港時間；提交日和遲交按第一次提交計；代改和代交也顯示操作人。

### 修正

- **導覽列**：拿走模板搜尋和快捷鍵，避免點進去被導回 Dashboard。
- **列表分頁**：跨來源時瀏覽器可以讀到總筆數，QR Codes 和其他列表才能翻到下一頁。
- **課程測試**：有結束日的入班測試改用尚未到期的日期，避免跨年後誤判為已完成。
- **E.CPA debit note**：右上角地址、電話和傳真改跟 Information for Remittance 同一字級。ABC 列印不變。
- **PIN 只顯示一次**：關閉 Staff 表單後再打開同一位員工，不再顯示剛才產生的 PIN。
- **員工 PIN 登入限流**：改按登入編號計算，同一來源用 `LOGIN_SHARED_RATE_LIMIT`，同一辦公室的同事不再互相卡住。
- **登入限流**：登入、refresh 和改密碼改按帳號計算，同一來源另設 `LOGIN_SHARED_RATE_LIMIT`（預設 300/minute）。Web 的 refresh 遇到 429、5xx 或斷線會重試，不再直接登出。
- **同時審批**：兩人同時處理同一行時只有先到的生效，後到的收到 409 並重新載入。

### 變更

- **CPA Invoices 列表與明細**：欄名改為 Total / Status，金額在上、狀態在下。收條編號由發票編號下面移到明細右上角（`Paid, Receipt no. R261217`）。明細 Period 只顯示月/年（`12/2026`）。Teacher 改 Staff，How billed 改 Billing，Per class 改 One-off。Credit Notes 同一套。補習社不變。

### 新增

- **E.CPA debit note**：Invoices 列印按單據 Team 只顯示該公司的 Version 1 和 Version 2。E.CPA 以 ABC 版面為底，信頭用 Eternity logo，信頭下不印灰色橫線，DEBIT NOTE 放在地址下面，匯款讀 Extra Details。對不到 Team 時用 DRJ。

### 修正

- **E.CPA debit note**：匯款資料行距收窄，Authorised signature 留在第一頁。ABC 列印不變。
- **E.CPA debit note 簽名**：簽名線加長。公司名靠左，Authorised signature 靠右。ABC 列印不變。
- **Invoices 列表欄寬**：CPA 不顯示 Staff 欄。Manual 標在發票編號下面。Status 和 Total 同一欄，上為狀態、下為金額。Actions 一列兩個按鈕。編號和金額不再折行。長 Team 名稱留在 Client 欄，不蓋住 Manual。Credit Notes 同一套。補習社仍顯示 Tutor 欄。
- **Invoice Staff 與 Client**：名單來自 Staff Management 和 Client Management，按所選 Team 的 Scan locations 篩選。登記在別的 Team、但可在這個 Team 掃描的人會出現。`GET /api/units` 加 `scan_location_id`。
- **Invoices 統計卡**：點 Paid 只留已付款的單。點 Bills、Invoice amount 或 Credit notes 回到全部。To collect 仍只留未收款的 Draft 和 Issued。
- **Shift 時間格式**：Start / End 只接受數字和一個冒號。`1600` 離開欄位後補成 `16:00`。字母不能留在欄位裡。
- **Policy Guide**：Regulatory purpose 改跟 Excel `1_AFRC_Policy_Guide` 第 1 節原文。

### 新增

- **Invoices 列表查詢**：統計卡跟目前篩選。加 Client 篩選，可打編號或名稱。點 To collect 只留 Draft 和 Issued。Export 下載目前列出的單。CPA 列表改用 Date 由至和快捷，Generate 仍選 Bill month。補習社列表仍用月份。
- **Credit note 連回原發票**（Migration **070**）：`tuition_invoices.source_invoice_id`。從發票開 Credit note 會帶入資料並記下原單。New credit note 可選原發票。原發票金額、狀態、To collect、收條不變。
- **Credit note 改 Qty 為負數**：新開的 Credit note 保留原 Price，Qty 乘 -1。舊單仍是負數 Price、正數 Qty。
- **Shift 時間選擇**：新增／修改更、模板、員工申請的 Start / End 右側加時鐘。打開後用 24 小時的 Hour / Minute 下拉，沒有 AM／PM。仍可打 `9:00` 或 `1600`，離開欄位補成 `09:00` 或 `16:00`。

### 部署

- CPA（`35.73.36.116`）、CCTH（`18.177.165.166`）和補習社（`57.180.114.85`）更新到 `main-bdc0d0b`，上線列表篩選與搜尋、可搜尋的更表模板清單，以及 CCTH 工時 Dashboard。更新前備份 `attendance_20261231_190250.sql.gz`、`attendance_20261231_190335.sql.gz`、`attendance_20261231_190404.sql.gz`。
- CCTH（`18.177.165.166`）匯入 2069 個 Client，登記 Team 和 Scan locations 都是 HR & Admin，Entity Category 為 Non-PIE；略過沒有 Client Code 的一列。同時建立 39 個共用請假 Shift template，並按 Manager List 重設 Primary Approver。Kenneth Chan 不在 Staff 名單，Team D 審批人只有 Conan Chan。更新前備份 `attendance_20261231_103916.sql.gz`。
- CPA（`35.73.36.116`）、CCTH（`18.177.165.166`）和補習社（`57.180.114.85`）更新到 `main-173238c`。上線 Login access、共用更表模板、AFRC Pass 規則，以及 CCTH 隱藏出勤與帳單頁。CCTH 辦公室登入改為 Manager List、David Yim、TL Kwong、Jenny Chan 和系統帳號；Director 改為 admin，Sarah Sze 改回 user。更新前備份 `attendance_20261231_102604.sql.gz`、`attendance_20261231_102718.sql.gz`、`attendance_20261231_102804.sql.gz`。
- CPA（`35.73.36.116`）、CCTH（`18.177.165.166`）和補習社（`57.180.114.85`）更新到 `main-f377390`，上線角色與職級篩選。更新前備份 `attendance_20261230_171548.sql.gz`、`attendance_20261230_171640.sql.gz`、`attendance_20261230_171713.sql.gz`。
- CPA（`35.73.36.116`）、CCTH（`18.177.165.166`）和補習社（`57.180.114.85`）更新到 `main-e2b3569`。CPA 和 CCTH 的員工登入改用 Employee ID，員工頁加入 Job Management；CCTH 81 位 Staff 的 Employee ID 補上電郵 @ 前面的部分。更新前備份 `attendance_20261230_163924.sql.gz`、`attendance_20261230_164028.sql.gz`、`attendance_20261230_164107.sql.gz`。
- 補習社（`57.180.114.85`）更新到 `main-fa17f0e`，上線按帳號計算的登入限流。更新前備份 `attendance_20261230_154903.sql.gz`。
- CCTH（`18.177.165.166`）匯入 HR 名單：14 個 Team、82 位 Staff、81 個 `user` 帳號及 6 個 Firm Grade，停用 11 個預設職級。匯入前備份 `attendance_20261230_154642.sql.gz`。
- CPA（`35.73.36.116`）和 CCTH（`18.177.165.166`）更新到 `main-fa17f0e`，補習社暫不更新。上線多位審批人、HR Review 及工時歷史。更新前備份 `attendance_20261230_153725.sql.gz`、`attendance_20261230_153828.sql.gz`。
- CPA（`35.73.36.116`）、CCTH（`18.177.165.166`）和補習社（`57.180.114.85`）更新到 `main-41f54f8`。CPA 和 CCTH 的 Invoices 列表與明細換新版面。更新前備份 `attendance_20261230_141739.sql.gz`、`attendance_20261230_141842.sql.gz`、`attendance_20261230_141926.sql.gz`。
- CPA（`35.73.36.116`）、CCTH（`18.177.165.166`）和補習社（`57.180.114.85`）更新到 `main-0d0b450`。E.CPA debit note 簽名線加長。更新前備份 `attendance_20261229_144105.sql.gz`、`attendance_20261229_144149.sql.gz`、`attendance_20261229_144219.sql.gz`。
- 新增 CCTH 站（EC2 `ccth-erp`，`18.177.165.166`）。品牌 CPA，Job Management 開。首次安裝到 `main-196d5d3`，資料庫只有 `superadmin` 和 `admin`。之後部署順序：CPA → CCTH → 補習社。
- CPA（`35.73.36.116`）和補習社（`57.180.114.85`）更新到 `main-da34eaa`。E.CPA debit note 匯款行距收窄。更新前備份 `attendance_20261229_062016.sql.gz`、`attendance_20261229_062103.sql.gz`。
- CPA（`35.73.36.116`）和補習社（`57.180.114.85`）更新到 `main-675a8ac`。E.CPA debit note 列印，Invoices 列表欄寬。更新前備份 `attendance_20261225_192852.sql.gz`、`attendance_20261225_192939.sql.gz`。
- CPA（`35.73.36.116`）和補習社（`57.180.114.85`）更新到 `main-187d395`。Shift 的 Start / End 加 24 小時時鐘。更新前備份 `attendance_20261221_072140.sql.gz`、`attendance_20261221_072228.sql.gz`。
- CPA（`35.73.36.116`）和補習社（`57.180.114.85`）更新到 `main-5a82fd8`。Invoice 的 Staff、Client 按 Scan locations 篩選，統計卡可點選，Shift 時間鎖定 `HH:mm`，Policy Guide 第 1 節跟 Excel。更新前備份 `attendance_20261221_063311.sql.gz`、`attendance_20261221_063356.sql.gz`。
- CPA（`35.73.36.116`）和補習社（`57.180.114.85`）更新到 `main-a88d149`。新 Credit note 保留 Price，Qty 乘 -1。舊單仍是負數 Price。更新前備份 `attendance_20261218_184843.sql.gz`、`attendance_20261218_184929.sql.gz`。
- CPA（`35.73.36.116`）和補習社（`57.180.114.85`）更新到 `main-168360e`，Alembic 069 → 070。Invoices 列表篩選、Credit note 連回原發票、Shift 改 24 小時制。更新前備份 `attendance_20261218_172239.sql.gz`、`attendance_20261218_172337.sql.gz`。
- CPA（`35.73.36.116`）和補習社（`57.180.114.85`）更新到 `main-acfb5ce`。ABC 與 DRJ 明細對齊，CPA Client 顯示 School & guardian，Emergency contact 改稱 Contact person。更新前備份 `attendance_20261214_123543.sql.gz`、`attendance_20261214_123629.sql.gz`。
- CPA（`35.73.36.116`）更新到 `main-ba078dd`。All Timesheets 和 Approvals 的 Status 欄不再被備註撐寬。更新前備份 `attendance_20261210_212239.sql.gz`。補習社未更新。
- CPA（`35.73.36.116`）更新到 `main-5d13e47`。Admin 的 Approvals 預設是 My teams，Job Management 表格的 Status 欄收窄。更新前備份 `attendance_20261210_210619.sql.gz`。補習社未更新。
- CPA（`35.73.36.116`）更新到 `main-fa24b9c`。Approvals 的 Admin 切換不再擠在一起，空的輸入欄游標不再消失或變白。更新前備份 `attendance_20261210_203151.sql.gz`。補習社未更新。
- CPA（`35.73.36.116`）更新到 `main-d77a836`。Approvals 表格改成跟 All Timesheets 同一套欄位。更新前備份 `attendance_20261210_200120.sql.gz`。補習社未更新。
- CPA（`35.73.36.116`）更新到 `main-b954916`，Alembic 067 → 068。更新前備份 `attendance_20261210_191618.sql.gz`。示範的 demo.kenneth、demo.raymond、demo.david、demo.grace、demo.iris 職級已是管 Team，demo.may、demo.jason 不是。補習社未更新。
- CPA（`35.73.36.116`）更新到 `main-4c330c4`，Alembic 062 → 067。手動複製的 compose 加了 `JOB_MANAGEMENT_ENABLED`，`.env` 設為 `true`；compose 和 `.env` 改之前已另存 `.bak_20261210_171456`。更新前備份 `attendance_20261210_172823.sql.gz`。之後用 `seed_job_demo.py --server` 載入 Job Management 示範，現有 4,744 個 Unit 和 19 個登入沒有改變。要刪除示範：`docker exec -w /app deploy-api-1 python seed_job_demo.py --remove --server`。補習社未更新。
- `Ubuntu-testing-deploy` 已改拉 `aqua-erp-suite` image。CPA 同補習社繼續拉本 repo `:main`。#M26 的切換前提已滿足，inventory 程式仍留在本 repo。
- 部署步驟寫進 `.cursor/skills/deploy-attendance/SKILL.md`。GitHub Actions 仍然只推 image，不自動 SSH 上機。
- `backup.sh` 同時打包上傳圖片（`uploads_<timestamp>.tar.gz`，經 `api` 容器），保留最近 14 份；`restore.sh` 可帶第二個參數還原圖片（#M25）。
- API 和 Web image 加 `HEALTHCHECK`（API 打 `/api/health`，start-period 60 秒蓋過 `alembic upgrade head`）。放在 image 入面，正式機手動複製的 compose 不用改（#M1 部分）。API 仍以 root 執行，見 §5 #M2 的 `chown` 步驟。
- `apps/api/.env.example`：`INVENTORY_ENABLED` 改為 `false`，補齊上傳相關變數，密鑰說明改指手冊 §3.6。`.gitignore` 加 `*.log`。

### 變更

- **全專案檔案對照**：手冊 §1.2 補上 API、Web 共用、Mobile、部署的檔案位置。改這些檔時先讀對應那張表。
- **畫面檔案對照**：手冊 §1.2 列出側欄畫面、員工更表和登入頁對應的頁面、元件、API 和測試。改這些檔時先讀這一列。
- **CPA Client 表單**：Job Management 開啟時，School & guardian 與 Entity Category、HKEX Stock Code 一起顯示。ABC debit note 的 Attn 仍印 Contact person name。
- **DRJ debit note**：頁面高度略短於 A4，頁尾感謝句留在第一頁。明細多到一頁放不下時仍會換頁。有說明但金額是 0 的行，Amount、Version 2 的 Price 和 Qty 留空，不印 `-`。
- **ABC debit note**：已開的 CPA Invoice 可以改 Date，列印跟這個日期。簽名線留在第一頁，闊度跟簽署公司名稱，名稱和線之間留空位簽名。Bill to、Attn 人名和地址同一欄對齊。金額為 0 的明細不印 `-`，Version 2 的 Price 和 Qty 同樣留空。說明換行使用較密行高，簽名線留在第一頁。ABC 和 DRJ 的 Remark 1 在空行之前，然後先空一行才印明細，明細最後再空一行，並補到 8 行。說明換行用較密行高。ABC 列印改回 Times New Roman，正文 11pt，行距比 DRJ 疏；Amount 欄 34mm，總額與明細同一字級。明細上下空行是半行。Total 行上方有橫線，左邊寫 TOTAL，金額欄印幣種符號加數字。Remark 2 用 8.5pt，行高跟到期句一樣。到期句用 9pt。ABC 付款改印該 Team 的 `bank_invoice`，沒有時仍讀舊的 `invoice_payment`。`**文字**` 印成粗體，跟 DRJ 相同。DEBIT NOTE 標題 16pt。信頭下面有一條灰色漸層橫線。簽名公司名用 Times New Roman、12px，簽名線距公司名 28mm。Remark 1 可從下拉插入 Professional fee。信頭欄位不變。不再印 `invoice_beneficiary` 等分行匯款欄。DESCRIPTION(S) 靠左。到期句上面多空半行。到期句和匯款說明之間多空一行。ABC 的 `bank_invoice` 行高是 1.8，不用在文字裡加空行。不再用 Annual return deadline 印提醒；`annual_return_deadline` 仍留在資料庫，舊單不搬去 Remark 2。Remark 2 預設空白，可從下拉選 Annual return reminder 插入固定英文，日期由用戶改 ________。Attn 改印 Client 的 Contact person name（`emergency_contact_name`），不再用監護人。CPA Client 表單的 Emergency contact 改稱 Contact person。補習社仍叫 Emergency contact。
- **Daily Timesheet 選員工自動帶資料**：頁頂改為選 Staff / Partner Name（姓名 · 編號），編號、Firm Grade、Primary Approver、標準工時從 Staff Management 帶出，唯讀。一般員工只有自己；Admin 及管 Team 職級可選自己 Team 的員工代填（`/api/timesheets/mine*` 加 `staff_unit_id`）。新端點 `GET /api/timesheets/access`。
- **All Timesheets 改為報表**：沒有 Approve／Query／HR 操作，管 Team 職級亦可開（側欄不再限 `JobAdmin`）。照 Excel 多角色紀錄 22 欄，加 8 張 KPI 卡（EP、EQR、Manager、Senior & Staff、Leadership %、OT、PIE、警示）。`/api/timesheets/review` 的 `status` 加 `any`，`scope=all` 開放給管 Team 職級。
- **Approvals**：表格改成跟 All Timesheets 同一套欄位（Status 加 Excel 22 欄），最前保留勾選。HR / Admin Verified 仍在這一欄，Admin 可改，其他人只讀。Admin 預設是 My teams，可改為 Assigned to me。沒有連 Staff 時仍留在 My teams。顯示代填人。
- **Summary Dashboard 照 Excel**：加 A 類別、B OT／OTL／CPD／假期對數、C 審計階段 PIE／Non-PIE、D 角色及 Leadership ratio、E 預算對實際（期間 OT、Budget Used %、各階段時數）。原本的 By Staff 及警示表保留。
- **Job Management 各頁**：Status 移到表格第一欄；日期篩選加快捷（Today、This week、Last week、Last 7 days、This month、Last month、Last 30 days）。
- **Job Management 表單**：專案、工時列和新增清單的對話框改為欄位名稱在輸入框上方，並按 Engagement、People、日期分組。Client 的 Entity Category 與 HKEX Stock Code 移到基本資料後面。新增按鈕帶圖示。
- **Policy Guide**：正文改跟 Excel 第 1 張的三節，並在六步使用說明加上畫面示意。開頭的操作步驟和例子保留。各頁表格標題與換行統一。說明頁再分成 What to do、Regulatory purpose、How to record 三個分頁。
- **本地示範帳號**：admin 連到員工 May Wong，superadmin 連到經理 Kenneth Ho。2026-12-07 那週有已提交的工時，Approvals 和 All Timesheets 預設看得到。
- **`seed_job_demo.py`**：Excel 路徑改由指令帶入。資料庫不在 localhost 時必須加 `--server`，否則直接退出；`--server` 不動 admin／superadmin，`demo.*` 用隨機密碼。新增 `--remove` 刪除整套示範（手冊 §1.8）。示範資料全部標明：Team 叫 Demo Team（`CCTH-DEMO`），Staff 和 Client 編號用 `CCTH-DEMO-`、名稱後加 `(Demo)`，Engagement 編號用 `DEMO-`，登入用 `demo.*`。
- **Job Management 側欄**：群組移到 Staff Management 下面。頁面次序改為 Policy Guide、Reference Lists、Engagement Master、Daily Timesheet、Approvals、All Timesheets、Summary Dashboard。Review 改名 Approvals，All lines 改名 All Timesheets。
- **Job Management 欄名跟 Excel**：側欄改為 Policy Guide、Daily Timesheet、Summary Dashboard、Engagement Master、Reference Lists。表單和表格用 Excel 的欄名，例如 HKEX Stock Code、FYE、Engagement / Activity ID、Entity Category (AFRC)。

### 新增

- **管 Team 的職級**（Migration **068**）：`job_list_items.can_supervise`，Reference Lists 的 Grades 加「Manages team」開關，預設 Partner、EQCR、Audit Director、Senior Audit Manager、Audit Manager 開。這些職級的員工可看及代填自己登記 Team 的工時，但不會有 Admin 權限。`timesheet_entries.entered_by_user_id` 記錄每行由誰輸入，只作紀錄，不擋審批。
- **Client 的上市資料**（Migration **067**）：Job Management 開啟時，Client 表單加上 Entity Category (AFRC) 和 HKEX Stock Code。School & guardian 一度被這兩欄取代，現已同時顯示。新增專案時選 Client 會抄下這兩欄，這個專案仍可改。
- **Reference Lists 可在表單新增**：工時表單、Staff 的 Firm Grade，以及 Approvals 的 HR status，都可以搜尋清單。Admin 在下拉找不到時可直接新增，不必先去 Reference Lists。
- **Job Management Review 拆成兩頁**：Review 只顯示審批人是自己的行。Admin 另有 All lines，看自己 Team 的全部已提交工時。
- **Job Management 第 6 步：Dashboard**（CPA 工時）：`/api/timesheets/dashboard` 按期間、Team、Staff、Job 計總時數、收費、PIE、OT、使用率及警示；每人另計培訓時數及 OTL 結餘；每個 Job 比較累計時數與預算。Admin 看自己 Team，其他帳號只看自己。新頁 `/attendance/job-management/dashboard`。
- **Job Management 第 5 步：Review**（CPA 工時）：`/api/timesheets/review` 列出審批人是自己的行，Admin 另可看自己 Team 的全部行。可勾選多行 Approve 或 Query（Query 必須寫備註），員工改好後再提交。不可審自己的行。Admin 可逐行設 HR status。新頁 `/attendance/job-management/review`。
- **Job Management 第 4 步：My Timesheet**（CPA 工時）：migration 066 加 `timesheet_entries`。已連 Staff 的帳號按週記工時，收費行必須有自己 Team 的 Active Job、角色、階段及工作內容；非收費行選活動。存檔時抄下審計職級；Submit week 提交並按規則定審批人。頁面顯示總時數、收費、PIE、OT、使用率及合規警示（過了歸檔日、EQR 在報告日後、報告日後非第 6 階段、逾期提交或未提交、當日超過 8 小時）。新頁 `/attendance/job-management/my-timesheet`。見手冊 §1.16、§10.4。
- **Job Management 第 3 步：Jobs**（CPA 工時）：migration 065 加 `jobs`，每個 Job 屬於一位 Client 及一個 Team，編號同 Team 內唯一，有負責合夥人、EQR、經理、預算工時、報告日；歸檔截止日（報告日 + 60 日）自動計算。`/api/jobs` 辦公室帳號可看自己 Team，Admin 可新增修改刪除。新頁 `/attendance/job-management/jobs`，版面同 Client Management。有 Job 的 Client 及 Team 不可刪除。
- **Job Management 員工連結**：migration 064 加 `users.staff_unit_id`（一個帳號對一位 Staff），Users 頁可選 Staff record；Staff 表單加 Audit grade 及 Default approver。只在 CPA 而且 Job Management 開時顯示。有員工用的職級不可刪除。
- **Job Management 第 2 步：Lists**（CPA 工時）：migration 063 加 `job_list_items`，放審計職級、專案角色、工時類別、審計階段、工作地點、人事狀態、非收費及假期代號。`GET /api/job-lists`（辦公室帳號）第一次讀時寫入 Excel 的預設值；新增、修改、刪除限 Admin。內置項目只可改名、改次序。新頁 `/attendance/job-management/lists`（Admin）。見手冊 §1.16、§10.4。
- **Job Management 第 1 步：Guide**（CPA 工時）：runtime flag `JOB_MANAGEMENT_ENABLED`（預設 `false`），`GET /api/features` 加 `job_management`。側欄加 Job Management 群組，現時只有 Guide（`/attendance/job-management/guide`），所有登入角色可開。品牌 `aqua` 隱藏這組。`deploy/docker-compose.prod.yml` 加 `JOB_MANAGEMENT_ENABLED`。見手冊 §1.16。
- ABC 借項通知單的 DEBIT NOTE 標題加底線，簽名公司名下面加一條橫線。
- CPA 列印視窗有四個按鈕：DRJ／ABC，各有 Version 1（Full）同 Version 2（價錢同數量）。版面由按鈕決定，唔再讀 `debit_note_template`。信頭、匯款、`invoice_payment` 仍然讀這張單所屬 Team 的 Extra Details，所以可以用 DRJ 版面配 ABC 的 JSON。ABC 版用該 Team 已上傳的 logo；D/N no. 直接印發票編號；日期寫成 `November 2, 2026`；Attn 印監護人 1 的姓名，地址欄印在 Attn 下面；表格高度同 DRJ；頁尾唔印 DRJ 圖。
- 員工更表登入卡加 Back to sign in，返回 ERP 登入頁。
- Staff Management 可按 Team（Aqua 叫 Location）篩選。篩選列不再留一個空的 Type 欄。
- 儀表板「currently on site」名單每人分行顯示 Team、最後打卡地點和時間。長文字換行，不再省略。說明改放名單下面。
- 員工更表頁下面加只讀 Shift Schedule（`GET /api/staff-shifts/team-week`）。只顯示該員工所屬 Team 的已確認更，包括同事。不能改、不能匯出。
- CPA 手動發票只留 Add line 和 Space。Add line 留空會印成一整行空白；打了說明和價錢就係一項費用。Space 是兩項之間的半行空隙，不會被下一項蓋掉。
- 有分成嘅薪資列印：第一頁保持原本糧單，第二頁印佣金 summary（已收發票、credit note、awaiting payment）。無分成仍然只印糧單。糧單抬頭公司名同 PAYROLL SLIP 同一字級。
- **申請更可選客戶**（Migration **061**）：員工申請更時可選這個 Team 已有的客戶，點名單或輸入編號／名稱。對不到的字不能提交。批核後客戶跟到正式更。空白仍然可以交。
- **CPA 客戶匯入**：Client Management 可上傳 DRJ 客戶名單 `.xlsx`。先預覽再寫入。新客戶登記 Team 是 DRJ，掃描地點是 DRJA 和 DRJ。同一客戶編號更新名稱、電話、地址；有聯絡人才改備註。結餘不匯入。名稱在第 39 字被切斷會標警告，仍然匯入。預覽可篩選全部問題、錯誤或警告，並在數字下寫明意思；有錯誤時先顯示錯誤。Aqua 沒有這個功能。
- 登入帳號可以改自己的密碼。右上角帳號選單，以及 User Management 的「Change my password」。要先輸入現在的密碼。`user` 仍然不能打開 User Management，也不能改別人的密碼。
- **Team 權限**（Migration **058**）：登入角色加 `user`（一般員工）。`user_locations` 記錄店長（`admin`）和一般員工可以開哪些 Team。GM（`superadmin`）不用指派，看全部。沒有指派的店長和一般員工登入後每頁顯示「未指派 Team，請聯絡 superadmin」（Aqua 顯示地點），API 不返回其他 Team 的資料。一般員工可以在被指派的 Team 開、改、作廢、刪除客戶、出席、QR、發票、收據；看不到薪資、時薪、分成、更表管理、帳號和 Audit Logs。店長在被指派的 Team 另外可以計薪、刪自己 Team 的薪資紀錄、批更、改更、重設 PIN，以及建立和修改自己 Team 的 `user` 帳號。刪 Team、刪帳號、看 Audit Logs 只限 `superadmin`。服務（`course_spus.location_id`）、line item（`course_skus.location_id` 必填）、發票 Job、更表模板改成每個 Team 一份。舊資料會複製到每一個現有 Team，新 Team 從空白開始。列印圖樣這次不拆。
- **年費**：`course_skus.billing_unit` 加 `yearly`。服務可以揀 Yearly (年費)。Generate 每年只在報名開始月份出一行（冇開始日就 1 月），其他月份跳過。
- **CPA 發票 JOB**（Migration **057**，**058** 改為每個 Team 一份）：`invoice_job_options`。手動發票行第一欄由 Period 改為 Job，下拉用該 Team 的清單（預設 AT、Discount、Non recurring、OT、OT - 6 months、OT - Monthly、OT - Odd、OT - Quarterly、PB、Recurring）。可以新增，確認後只加入這個 Team；可以刪除選項，只影響這個 Team，已經寫在舊單上的字保留。Aqua 的月份欄不變。
- **CPA 發票：Remark 1／2、幣種、列印版本、分幣種合計、分成分幣種**（Migration **056**）：`tuition_invoices.top_notes`（Remark 1，可空）、`tuition_invoices.currency`（`String(3)`，預設 `HKD`，允許 HKD／USD／CNY／EUR／GBP／SGD／JPY，其他值回 422）、`tuition_receipts.currency`、`payroll_records.commission_other`（JSON，可空）。手動發票建立／PATCH 可帶 `currency`、`top_notes`（未 Paid 先可改）；自動 Generate 嘅單一律 HKD；由發票開 credit note 時前端帶返原幣種。收條只可合併同一幣種嘅發票，混幣 422 `All invoices on a receipt must use the same currency`，收條 `currency` 由發票帶出。薪資分成：`commission_pay` 只計 HKD 發票，非 HKD 按幣種寫入 `commission_other`（`{currency, base_total, amount, count}`），**不**入 gross／net；`GET /payroll-records/{id}/commission-detail` 每行加 `currency`，另有 `other_currencies`。Web（CPA 先見）：手動發票加 Remark 1、Currency；底部 Remark 改叫 Remark 2；列印前（發票對話框 Create & Print／Save & Print、發票列表列印圖示）彈出版本選擇：Version 1 Full（DESCRIPTION／AMOUNT）或 Version 2（DESCRIPTION／PRICE／QTY／AMOUNT）；debit note 列印 Remark 1 喺標題下、Remark 2 喺明細表下，金額欄同 Total 用該單幣種符號，金額 0 印 `-`。發票列表統計卡、收條統計卡按幣種合計（`HK$9,000.00 · US$500.00`）；新收條頁混幣有警告並禁止提交；收條列印、薪資詳情、Payroll Review、薪資單列印顯示其他幣種分成。Aqua 畫面同列印不變。
- CPA debit note 嘅 Remark 1 改為印喺明細表第一行（喺描述欄，計入最少行數，表格高度不變），Remark 2 仍然喺表下面。新收條頁 Amount 欄前綴跟所選發票幣種符號，唔再寫死 `HK$`。

- **CPA 學費發票**：品牌 registry 加 `manualInvoiceDefaultLines`、`manualInvoiceMaxLines`、`invoicePrintTemplate`。手動發票開單行數跟品牌（aqua 仍然 1 行、最多 5 行；cpa 1 行、最多 100 行）。`APP_BRAND=cpa` 時手打發票編號上限由 999999 放到 PostgreSQL INTEGER 上限 2147483647，可以入 `202611001` 呢類 YYYYMM####；aqua 上限不變。cpa 列印改用 DRJ debit note（信頭同頁尾係 SVG）；aqua 列印模板不變。退款單兩邊都用原本版面。
- **Per-server 品牌（runtime theming）**：API 新增 env `APP_BRAND`（預設 `aqua`）與公開端點 `GET /api/branding` → `{"brand": "<key>"}`；web 新增 `src/config/brands.ts` registry（`title`／`loginTitle`／`footerName`／`logo`／`primaryColor`／`hiddenRoutes`／`terms`／`manualInvoiceDefaultLines`／`manualInvoiceMaxLines`／`invoicePrintTemplate`）同 `useBranding` composable（fetch 一次、失敗落返 `aqua`），套用至分頁標題、navbar 標題／logo、登入頁標題、頁尾名、可選 primary 色覆寫、`hiddenRoutes` 側欄過濾＋router guard 導 dashboard。`aqua` 品牌所有覆寫係 no-op，畫面同之前完全一樣；CPA 設 `APP_BRAND=cpa`（內容暫為 placeholder）。

### 變更

- CPA DRJ debit note 列印：信頭 PNG 加高到約 52mm；DN NO／DATE 從右緣左移約 15mm；正數單標題改印 DEBIT NOTE。表頭 DESCRIPTION(S) 靠左、AMOUNT 靠右；表身先空一行；金額貼住該行描述最後一行。Remark 2 在 Total 左側，Total 固定在金額欄下緣。`invoice_payment` 的 `**文字**` 印成粗體。
- CPA Generate 按服務的 Team 開單，不再跟客戶的登記 Team。同一個客戶同一個月份可以有多張草稿，每張一個 Team。補習社仍然一個學生一個月一張。已經 Issue 的舊單不會自動搬走（Migration **062**）。只選一個 Team 跑 Generate 時，舊草稿上其他 Team 仍然有效的行會保留，等該 Team 或全部 Team Generate 才搬；`needs_credit_note` 只列選定 Team 的已出單，並按客戶全部有效報名判斷，不會把其他 Team 的服務當成已停。
- CPA 列印的 DRJ 按鈕讀 Team code 或名稱係 DRJ 的 Extra Details。ABC 按鈕讀 Team code 或名稱係 ABC 的 logo 同信頭。匯款資料（`invoice_beneficiary` 起）讀這張單所屬 Team。客戶、Attn、地址同明細仍然係這張單。
- 補習社（aqua）網頁側欄、登入頁、載入畫面、瀏覽器圖示，以及手機 app 的 icon、splash、登入標誌，改用盈達標誌。CPA 仍然用 E 標誌。網頁載入畫面的盈達標誌只在確認是補習社後出現，CPA 載入時只有轉圈。
- 個人工時表改成 Time Record Sheet。欄位是 Date、Shift、Client ID、Time、Location (ENG)、Hour (*)、Note，七欄固定寬度放在 A4 直向。Date 印星期加日/月/年。Client ID 有編號印編號，否則印名稱。
- 服務（課程）表加 Team 欄，在 Name 同 Subject 之間。
- 發票統計卡底下只留月份，不再重複 Team 名稱。

### 修正

- **Job Management 表格的 Status 欄**：收窄到標籤本身的寬度。狀態下面的備註不再把 All Timesheets 和 Approvals 這一欄撐到 220px。
- **輸入欄游標**：空的輸入欄不再用透明的輸入框接滑鼠。滑鼠移上去時，游標保持深色，不會消失或變成白色。所有表單都適用。
- **Approvals 的 Admin 切換**：Assigned to me 和 My teams (admin) 不再被擠在篩選列裡，兩個按鈕按文字寬度分開顯示。
- **員工不能再自己改 Firm Grade 和 Primary Approver**（§5 #M28）：移除 `PATCH /api/timesheets/mine/profile`。這兩欄只由 Admin 在 Staff Management 改；職級現在亦決定能否看 Team，所以必須鎖住。
- Engagement Master 的 Actions 欄在橫向捲動和滑過列時不再透出旁邊的姓名或狀態標籤。狀態和上市標籤與列頂留一點距離。
- Web typecheck 在 GitHub Actions 把 Node heap 提到 4GB，避免 `vue-tsc` 記憶體不足而發不出 Web image。
- 員工可以補交過去日期的更，仍然要等辦公室批准。辦公室批准已過日期的申請也可以。地點和時間重疊的檢查不變。
- 主頁「仍在場」名單每人兩行：姓名同 Team，時間同最後打卡地點。
- 地點／Team 卡片的英文名和中文名太長時會換行，最多兩行，不再蓋住右邊的小標誌。
- 香港日的時間篩選改用 UTC 瞬間比較，日結自動簽退也改存同一個 UTC 瞬間。庫存異動列表和異動彙總用同一個香港日。SQLite 把時區當文字排，凌晨 0 點到 8 點的打卡會掉出當日範圍，Day-end、當日彙總、員工掃描列表和庫存異動日期篩選在這段時間會是空的。PostgreSQL 正式機原本就按瞬間比較。
- **Team 權限缺口**：`/api/student-profiles/{unit_id}` 讀、建、改、刪都檢查學生的登記 Team，其他 Team 回 403。`GET /api/attendance-summaries/{id}` 檢查 Team；`/overview/stats` 只計自己 Team。`POST /api/attendance-summaries/generate` 只重算和清理自己 Team 的 unit（之前會重算全公司，也會刪其他 Team 的孤兒列）。`POST /api/auto-checkout/run` 和 `/status` 只處理自己 Team 的 unit。新增 `tests/test_team_scope.py` 案例。
- QR 驗證失敗只回 `Invalid QR`，不再回傳 JWT 例外內容（#L5）。`/api/health` DB 連不上只回 `Database unavailable`，細節寫 log。
- 新密碼（建立帳號、改帳號密碼、改自己密碼）超過 72 bytes 回 422；bcrypt 會靜默截斷超出部分（#M8）。登入密碼加 128 字上限，舊密碼照舊可以登入。
- Summaries／Payroll／學費發票 Generate 加 PostgreSQL advisory lock，兩個人同時按時後到的回 409，不再撞成 500（#M17）。
- `GET /api/users` 一次載入所有帳號的 Team 指派，不再每個帳號查一次。
- 登入大約 30 分鐘後被彈走。HTTP 正式機把續期 cookie 標成 Secure，瀏覽器不會保存。現在只有真正的 HTTPS 才加 Secure。續期失敗時，進行中的請求會停住等跳轉，不會每個請求各彈一次錯誤。
- 改自己的密碼時，現在的密碼不對會留在視窗並顯示錯誤，不會登出。兩個品牌都是這樣。

### 變更

- 申請更的客戶欄改到 Notes 下面，跟 Close 同一行。管理員新增或修改更時，同一個位置也可以選這個 Team 已有的客戶。週格會顯示客戶編號同名稱。
- Location 私人附件可選月份改為去年 1 月至今年 12 月，再加明年 1 月（25 個月，香港日曆）。更早的檔案仍會自動刪除。不再使用 `ATTACHMENT_RETENTION_MONTHS`。
- Mobile 拆成兩套可同時安裝的 APK。`preview`／`production` 連補習社（`57.180.114.85`，名稱 AQUA Attendance）；`preview-cpa`／`production-cpa` 連 CPA（`35.73.36.116`，名稱 AQUA ERP，套件 `com.aqua.erp`）。說明頁環境字改為 CPA 或補習社。
- Location / Team 編輯視窗加寬。Photos 的 Icon 與 Main photo 並排，圖片置中，可拖放上傳；按 Preview 或點圖開大圖。Attachments 同樣以完整縮圖顯示，可點開預覽再下載。Inventory 貨品圖沿用同一個上傳格，也有預覽。
- CORS 只允許 GET／POST／PUT／PATCH／DELETE／OPTIONS 和 `Authorization`、`Content-Type`、`Accept`、`Accept-Language`、`X-Request-ID` header（#M7）。
- Web router guard 只放行 `/attendance*`、`/staff/*`、`/login`、`/not-authorized`、根目錄和 404；其他 Vuexy 模板網址（landing、pricing、`/pages/authentication/*` 等，之前不用登入也打得開）導去 Dashboard。模板檔案未刪（#L3）。
- `apps/web/src/api/attendance/staffShifts.ts` 改用 `FetchOptions<'json'>`，`npm run typecheck` 零錯誤。CI 的 Web job 和 `docker-publish.yml` 加 `npm run typecheck`，Web image 要 typecheck 通過才推。
- 手冊 §5：#H6 午休扣除、#M14 自動簽退排程改為用戶決定暫緩；#M16（void 已即時重算當日彙總）、#M18（掃碼以「現在」為最新一筆，直接設狀態；其他路徑都會 recompute）核對後確認已無缺口；新增 #M27、#L14。§6.4／§10.3 Alembic head 改為 060。
- 側欄、載入畫面、瀏覽器分頁圖示同手機 App 圖示改用新的 E 標誌。Aqua（補習社）同 CPA 共用。借項通知單的 DRJ 信頭不變。
- CPA 發票列表統計卡改為 Bills、Invoice amount、Paid、To collect。Invoice amount 是未取消單的合計。Aqua 仍然是 To collect、Paid、Drafts、Bills。
- 更表：批核前看得到申請 Notes；批准後更表和員工頁看得到 Notes。被拒的申請由員工自己刪走。補習社同 CPA 都是這樣。
- 手動發票可以只 Save（淺紫色），不必列印。補習社同 CPA 都有。列印版本只問 CPA；補習社的 Save & print 直接列印。
- CPA 手動發票：Esc 關閉視窗；Add Item 的堂費顯示 One-off；價錢欄加闊。Remark 1、明細、Remark 2 貼在一起，明細變多時 Remark 2 才向下移。發票列表第二行顯示開單日期，補單標籤在狀態下面一行。Aqua 的視窗和列表不變。
- CPA 手動發票可以拖行或用上下箭嘴改次序。Job 可以留空，空白不彈建議；打字才列出已有名稱，新字只留在該行。視窗全螢幕，明細佔中間空白，Job 顯示完整名稱，明細欄自動換行，最長 255 字。價錢和數量可以是 0。負數銀碼改為括號，例如 `(HK$800.00)`。Aqua 維持原本發票視窗和減號。
- 員工申請更可以填 Notes，兩個品牌都有。CPA 的堂費顯示改為「One-off (一次性)」，包括清單、下拉和提示。Aqua 仍然顯示堂費。
- 用報名編號或員工編號直接讀寫時，也會檢查 Team。不屬於自己 Team 的報名和員工薪資回 403。
- admin 或 user 不選 Team 出單時，只處理自己被指派的 Team。手動簽到沒填地點時，用學生所屬 Team 做檢查。
- 複製到各 Team 的 line item 編號不再帶 Team 字尾（例如 `A001-37fc18` 改回 `A001`）。編號改為每個 Team 內唯一。
- 服務頁列出 line item 時，上課日存成 `{}` 的舊資料會令整頁 500。讀取時把非清單當成沒有上課日，Migration **059** 把這些列改回 `[]`。
- `user` 登入後可以打開自己 Team 的客戶、出席、QR、服務、發票和收據頁。之前這些頁面一律要求 `admin`，所以會被送回 Dashboard。
- `admin` 可以刪除自己 Team 的薪資紀錄。其他 Team 的紀錄回 403。`superadmin` 仍然可以刪任何 Team 的紀錄。
- `admin` 可以建立和修改自己 Team 的 `user` 登入帳號（重設密碼、停用、指派自己已有的 Team）。不能建立或改成 `admin`／`superadmin`，不能刪帳號，也不能拿走這個帳號在其他 Team 的指派。`superadmin` 仍然管理全部帳號。
- 帳號頁角色顯示 superadmin／admin／user。提示跟品牌用字：Aqua 用 location／student／地點，CPA 用 team／client／Team。畫面配置不變。
- 測試機同本地關掉 Inventory（`INVENTORY_ENABLED=false`，CPA 側欄隱藏）。模組暫時留住，之後會移除。
- CPA 收據列印改用 debit note 同一版面，標題是 OFFICIAL RECEIPT，編號標成 NO.。Aqua 收據版面不變。
- 年費的價錢欄提示寫明每年出一次、在開始月份（沒有開始日就在 1 月）。CPA 發票 Job 要先確認先會加入清單；刪除選項會再問一次。打錯的字不會自動存進清單。
- CPA 地點（Team）編輯的 Contact Person 改為 5 行文字框（最長 255 字）。Aqua 仍然是單行。
- CPA 借項通知單的圓形 logo、信頭同頁尾改用 DRJ 圖片，版面跟公司樣稿（表格留空行、總額貼在金額欄下面、頁尾在頁底）。付款方法只讀該 Team 的 `details.invoice_payment`，冇填就留空。BILL TO 名稱一行、地址下一行，地址太長會在逗號後面換行，同一段地址不會被拆開，名稱不附編號。DN NO 係客戶編號/單號/年份，日期係日/月/年。Aqua 學費發票不變。
- CPA 品牌將 Courses／Course 顯示為 Services／Service，Class／Classes 顯示為 Line item／Line items（課程管理、名冊、發票欄）。新增服務彈窗的 Subject／Chinese name／English name 顯示為 Group／Name／Sub-name。新增 line item 彈窗的 Chinese name／English name／Campus／Teacher / staff 顯示為 Name／Sub-name／Team／staff。Aqua 用字不變。名冊標題在 CPA 顯示為 Recurring Service。名冊的 Join a student／Student／Find student 顯示為 Enrollment／Client／Find Client。名冊狀態只顯示 Active 或 Inactive。發票頁標題顯示為 Invoices，帳單表 Student 顯示為 Client，地點選擇顯示為 Team，全部地點顯示為 All Teams。帳單表 Tutor 顯示為 Staff。手動發票跟同一套用字：Student name／Tutor／Location (logo) 顯示為 Client／Staff／Team，Month／Bill month 顯示為 Period，Add a class 顯示為 Add Item。手動發票價錢可以是 0。收據頁同新增收據的 Location／Student／All locations／Month 顯示為 Team／Client／All Teams／Period。地點管理頁同側欄在 CPA 顯示為 Team Management，Location 顯示為 Team。CPA 畫面凡是 Student、students 或「學生」都顯示為 Client。Aqua 用字不變。
- 學費發票列表 Student、Classes 欄加闊（22%／32%），長名最多顯示兩行。
- 課程管理班次表改為固定欄寬：Name 36% 並可換行，Schedule／Billing 不再食走右邊空位。

## [2026-11-12]（Inventory 名稱、地點卡片、金額欄）

### 變更

- **中文名唔再必填**（Inventory 主檔：倉庫、品牌、分類、貨品、產品、供應商、客戶）：`name_zh`、`name_en` 至少填一個；`name_zh` 留空時伺服器用 `name_en`（trim 後）填入，所以所有顯示、單據快照、報表、列印照舊讀 `name_zh`，冇 migration。更新時 `name_zh` 傳空字串會用同一請求嘅 `name_en`，兩個都空回 422（`Enter a Chinese or English name.`）。Items CSV 匯入只有 `name_en` 嘅行亦可以。表單移除中文名必填，打開舊資料時若 `name_zh` 等於 `name_en` 會顯示為空。
- 地點卡片封面 logo 背景改白色，並加底邊線。
- 單據明細表（採購單／銷售單／發票／貸項單等）金額欄闊度 100px → 130px 並不斷行。

### 修正

- 有標題嘅彈窗（全站）第一個欄位嘅浮動標籤被裁走：`styles.scss` 蓋過 Vuetify `.v-dialog > … > .v-card-item + .v-card-text { padding-top: 0 }`，改為 8px。
- 分類與品牌頁「New category」打開時 Parent category 顯示 `[object PointerEvent]`（點擊事件被當成上層分類 id）。
- 品牌／分類彈窗移除 Name (English) 嘅「Optional. 選填」提示（中英文名填一個即可）。

## [2026-11-10]（Inventory 貨品頁改版）

- 庫存異動 **effective date**（Migration **055**）：`inventory_movements.effective_date`（DATE 可空，有索引）。GRN Confirm 寫入 `receipt_date`，補舊收貨單喺異動紀錄同報表（`GET /movements`、`/reports/movements-summary`、`/reports/write-offs` 日期篩選）跟實際收貨日；排序同 `balance_after` 仍用 `created_at`。`InventoryMovementOut` 加 `effective_date`；Postgres 升級時回填舊 GRN 入庫異動；異動頁日期格顯示「Received DD/MM/YYYY」。新增 API 測試。

- 收貨單（GRN）日期更正：Draft 收貨單詳情 ⋮ 選單新增 **Edit date & notes**（用現有 `PATCH /goods-receipts/{id}`），詳情顯示 notes；建立表單 Receipt date 加提示（補舊單填實際日期）；Void 選項說明加「日期錯咗可以作廢再開過」。新增 API 測試：draft 可改 `receipt_date`、已確認 409。

- 貨品彈窗規格編輯器：Option name／Values 會建議其他貨品用過嘅規格同選項（大小寫自動對齊，可「Add all」，仍可輸入新嘅）；純前端，由現有產品 `options` 推算（`utils/inventoryGoods.ts` `buildOptionSuggestions`，附單元測試）。

- Inventory **Start Here**（`/attendance/inventory/workflow`）改為中英並列（英文為主，中文在下）：開始前加到 4 步（加入分類與品牌）、新增「Items and variants 貨品與規格」說明區（附新圖 `public/inventory-variants.svg`、要記住清單、開發人員面板）、新增「Maintain items」工作、新增 FAQ；`public/inventory-workflow.svg` 頂部加「0. Item setup」帶。

- 貨品頁、分類與品牌頁、貨品彈窗改為英文介面（提示可附粵語）；`seed_inventory.py` 新增 `--catalog`（品牌／子分類／多規格貨品 demo 資料，`--reset-demo` 會一併清除）。

### 新增（Inventory 品牌、子分類、多規格貨品）

- **品牌同兩層分類**（Migration **054**）：新表 `inventory_brands`（`name_zh`／`name_en`／`is_active`，名稱 trim 後唔分大小寫唔可重複，409）；`inventory_categories` 加 `parent_id`（自我 FK，RESTRICT，有索引，最多兩層）；`inventory_products`、`inventory_items` 加 `brand_id`（FK RESTRICT，可空，有索引）。品牌同分類互相獨立。新 API `GET/POST /api/inventory/brands`、`PATCH /api/inventory/brands/{id}`（Admin，無 DELETE）；分類規則：上層要存在且係頂層、有子分類嘅分類唔可以掛上層、同層重名 409。`GET /items`、`GET /products` 加 `?brand_id=`，`?category_id=` 會包含子分類。
- **產品（多規格貨品）一次過儲存**：`POST/PATCH /api/inventory/products` 可帶 `skus`（每行有 `id`＝更新、冇 `id`＝新增；編號、規格值、售價、入貨價、其他成本、條碼、安全庫存、啟用）。全部喺同一個 transaction，驗證失敗就乜都唔寫入。SKU 名稱一律由產品名＋規格值計出；產品改名稱／分類／品牌／單位會同步到所有 SKU。加新規格 key 時要喺同一次請求為所有現有 SKU 補值，否則 422。`generate-skus` 端點保留但頁面唔再用。Options 組合數上限 200。
- **庫存總數 `on_hand`**：`InventoryItemOut` 加 `on_hand`（所有倉庫 `quantity` 總和），列表同產品內嵌 `skus` 都係分組一次查詢，冇 N+1。
- **CSV**：Items 匯出加 `brand` 欄，`category` 欄子分類輸出為 `上層 > 子分類`；匯入接受路徑或單一名稱（單一名稱撞多個分類時報錯，要用路徑），未知品牌報錯（唔會自動建立）；舊 CSV（冇 brand 欄）照樣入到。

### 變更（Inventory 貨品頁）

- `/attendance/inventory/items` 改版：一行一件貨（多規格貨品可展開睇規格），新增貨品用單一彈窗（可開「多個規格」並喺表格填各規格價錢），搜尋／品牌／分類篩選，顯示售價、庫存同狀態。分類同品牌移到新頁 `/attendance/inventory/categories`，貨品彈窗內亦可即時新增。

## [2026-11-10]（Inventory SPU／SKU）

### 新增（Inventory 產品 SPU）

- **SPU 層**（Migration **053**）：新表 `inventory_products`（`code` unique、名稱、類別、單位、圖、`options` JSON、`is_active`）；`inventory_items` 加 `product_id`（FK `inventory_products.id`，RESTRICT，可空，有索引）同 `variant_attrs`（JSON，可空）。1 個 SPU 對 N 個 SKU，SKU 仍然係 `inventory_items` 嘅真實 row，庫存、流水、單據 FK 不變。新 API `GET/POST /api/inventory/products`、`GET/PATCH /api/inventory/products/{id}`、`POST /api/inventory/products/{id}/generate-skus`（Admin）；`GET /api/inventory/items` 加 `?product_id=`。`skus` 同 `sku_count` 係計出嚟嘅回應欄位，唔入庫。Options 組合數上限 200；已有 SKU 缺新 option key 時產生 SKU 回 409，要先補值。Items 頁加「Add Product (SPU)」、按產品分組顯示 SKU、一鍵產生 SKU 彈窗；Item 彈窗可揀 Product 同規格值。

## [2026-11-05]（Inventory 開始頁）

### 變更（Inventory）

- **Start Here** 改成倉庫流程：先開倉庫、品項、期初數量，再進貨、銷售、調撥、盤點、客戶退貨和採購退貨。Quick Fulfill 寫明出貨單和收據是可勾選。盤點、異動、估值報表裡的「分校」改為「倉庫」。

## [2026-11-04]（Inventory 倉庫脫鉤）

### 新增（Inventory 倉庫）

- **Inventory 倉庫同打卡中心脫鉤**（Migration **052**）：新表 `inventory_warehouses`。庫存、流水、盤點、單據嘅 `location_id` 改為 `warehouse_id`，指向倉庫；升級時沿用已被引用嘅中心 id，所以現有數量同單號系列不變。單號改用倉庫 code。新頁 `/attendance/inventory/warehouses`（Admin）可以新增、編輯、停用；有庫存或單據嘅倉庫不能刪（409）。

## [2026-11-04]（Inventory 商品欄位）

### 新增（Inventory 商品欄位）

- **Inventory 商品新欄位**（Migration **051**）：`inventory_items` 加 `barcode`（String(100)，可空、有索引、非 unique；API trim 後空白存 NULL）同 `other_cost`（Numeric(10,2)，可空、≥0）。Item dialog 加 Barcode 同 Other cost 兩格；Items CSV export／import 加 `barcode`、`other_cost` 欄（舊 CSV 冇呢兩欄照樣入到）。

### 修正（Inventory）

- **New Invoice 打開即報錯**：`@click="openCreate"` 將點擊事件當成銷售單 id（`path.so_id` 錯誤、選單顯示 `undefined`）；而家打開時選單為空，錯誤顯示喺 dialog 內，從銷售單跳過嚟會預選並顯示正確標題，銷售單選單改用 server 搜尋（`GET /inventory/sales-orders?search=`）。
- **Paid by 下拉顯示 `[object Object]`**：選項改用 `title`。
- **Stocktake apply** 改為按差異調整（即時庫存 + 點數差異），唔再覆蓋開單後嘅出入貨。
- 取消銷售單會刪除其 draft 發票；已取消銷售單嘅發票不能 Issue。
- 折讓單按比例攤分發票整單折扣，有折扣發票可全數折讓；已全數收款發票嘅 Create Credit Note 停用。
- Items 搜尋（API／頁面）包含 barcode；CSV import 舊格式（冇 barcode／other_cost 欄）唔再清空呢兩欄，`NaN`／`Infinity` 當錯誤行；庫存移動日期篩選按香港日；Delivery Order confirm 鎖定發票行。

### 變更（Inventory 商品欄位）

- **加品項合併規則**：`useInventoryLinePicker` 只喺同品項**而且單價相同**（`unit_cost`／`unit_price`，空值當 0）先合併數量；單價唔同就保留兩行，唔彈提示。
- **效能（內部）**：銷售單、出貨單、採購單、收貨單、退貨單列表由逐行查詢改為批次載入（`_so/_do/_po/_grn/_prt_details_batch`，單張 detail 共用同一段程式，輸出不變）；新增 `tests/test_inventory_list_batching.py` 比對列表同單張輸出，並斷言 1 張同 5 張單嘅 SELECT 數量相同。
- **修正**：`PATCH /inventory/goods-receipts/{id}` 改行時按 PO＋品項解析 `po_line_id`（同建立時一樣，並驗證屬於該 PO），確認後 PO `received_qty`／狀態會正確更新；新增測試。

- **Inventory 全模組操作提示**：`AppToastStack` 掛到 `App.vue`（移除 units／tax 頁各自掛載）；所有 inventory 成功操作改用 `useToast`，移除頁面 `actionSuccess`／`actionError` 橫額；彈窗內出錯顯示喺彈窗內（dialog-local VAlert），頁面層級操作出錯用 error toast。
- **加品項回饋**：新 composable `useInventoryLinePicker`（PO／SO／GRN／PR 行）——重複品項合併數量（info toast「Qty +n for SKU」）、停用品項拒絕（warning toast）；SO 無可用庫存時提示。
- **彈窗統一**：分段標題（`text-overline`）、闊度 560／900、手機全螢幕（`useDisplay`）、`VDivider` 分隔動作列；GRN／PR 行表加 Line total 同 Subtotal；Payment／Customer／Supplier 彈窗分段排版。
- **格式**：新 `utils/inventoryDisplay.ts` `formatMoney()`（`HK$1,234.50`，空值 `—`）取代各頁 `fmtMoney`／`toFixed`（列印版面不變）；movements／stocktakes 日期用 `formatAttendanceDateTime`（香港時間）。
- **空白狀態**：新 `InventoryEmptyState` 組件（圖示＋文字＋新增按鈕）。
- `GET /inventory/dashboard` 加 `overdue_days`（`INVENTORY_INVOICE_OVERDUE_DAYS`），Dashboard 逾期說明不再寫死 30 天；Reports 逾期欄位改標示「31 天以上」（對應固定賬齡分檔）。

- **「Cost price」改名「Purchase price」**：Item dialog label 同 Items 表頭（「Cost」→「Purchase price」，列表加埋「Other cost」欄）改名；DB／API 欄名 `cost_price` 不變。

## [2026-10-29]（員工掃碼）

### 新增（員工掃碼）

- **Mobile 員工掃碼打卡**：員工可以用員工編號 + 6 位 shift PIN 登入 mobile app（`POST /api/staff-shifts/login`，token type `staff_shift`，12 小時，無 refresh），喺自己允許嘅地點掃**其他人**嘅 QR 簽到／簽退，並睇返今日自己掃嘅紀錄。
  - 新端點（staff token 專用，admin token 會 401）：`POST /api/staff-shifts/attendance/scan`、`POST /api/staff-shifts/attendance/scan/preview`、`GET /api/staff-shifts/attendance`（伺服器強制今日香港日＋`recorded_by_unit_id`＝登入員工）。員工冇手動更正／作廢權限。
  - Migration **050**：`staff_profiles.can_take_attendance`（NOT NULL，預設 true，舊員工自動有權；Admin 喺員工資料嘅「Can take attendance (mobile scanner)」取消權限）＋ `attendance_events.recorded_by_unit_id`（FK `units.id` ON DELETE SET NULL，有索引）。
  - 員工掃嘅事件 `recorded_by_unit_id`＝掃碼員工、`recorded_by_user_id`＝空；CSV export 加 `recorded_by_unit_id` 欄（喺 `recorded_by_user_id` 之後）。
  - `/api/staff-shifts/login`、`/me` 回 `can_take_attendance`；`/api/staff-shifts/locations` 加 `code`／`region`／`is_active` 欄位。
  - 掃碼共用邏輯搬到 `app/services/attendance_scan.py`；`record_scan`／`list_events` 支援 `recorded_by_unit_id`。
- **Mobile app**：登入頁加 Admin / Staff 切換（staff 用員工編號 + PIN）；staff session 只有 Help tab，`can_take_attendance=true` 先有 Scanner 同 History（History 只顯示今日自己掃嘅紀錄）。
- **Web**：員工編輯框 Staff profile 區加「Can take attendance (mobile scanner)」checkbox，新員工預設勾選。

### 修正（員工掃碼）

- `POST /api/attendance/{id}/void` 漏 import `selectinload`，作廢打卡會 500（CI pytest 3 個失敗，image 未 build）。

## [2026-10-29]

### 變更（Join a student）

- **Courses 名冊「Join a student」**：揀咗已經喺班嘅學生唔再顯示「This student is already in the class.」鎖掣。堂費（per_session）班個掣變 **Top up sessions**：新增一筆 `enrollment_purchases` 記錄（表單結束日遲過現有結束日時順便延長 `end_date`；ongoing 唔郁；開始日唔改）。月費（monthly）班個掣變 **Update**：自動填返現有開始／結束日同價錢，撳落去 PATCH 日期同價錢。已在班學生唔佔新位，容量滿都頂得。
- **API**：`POST /course-enrollments/{id}/purchases` 而家會寫 audit log（`enrollment_purchases` / `CREATE`）。
- **Top up 日期檢查**：開始日（即 `purchased_at`）早過該筆報名嘅 `start_date` 會鎖掣；留空就用今日，今日早過開始日則用開始日。表單下面預覽計費窗會延長定唔變（結束日早過現有唔會縮短）。同一日同堂數已有購買時彈確認框，防重複撳。後端 `POST /course-enrollments/{id}/purchases` 對 `purchased_at < start_date` 回 422。
- **購買紀錄顯示**：Sessions 欄唔再用 tooltip，改為撳一下喺該行下面展開「Purchase history」表（日期／堂數／價錢／billed 狀態／備註＋總數）；堂費班 **Edit** 對話框都有同一個表（共用 `EnrollmentPurchaseHistory.vue`）。
- **Join a student 提示精簡**：表單下面最多一行狀態（例如 `In class · 37 sessions · 2026-10-01 → 2026-11-30 · extends to …`）加一行真正阻擋嘅錯誤；「請填堂數」之類提示只放喺掣嘅 title。

## [main-f7bec86] - 2026-10-27（後續）

### 新增（10-27 後續）

- **Inventory 商品副圖**：每件商品 1 張主圖（`image_url`）+ 最多 2 張副圖（`sub_image_urls`，JSON，Migration **049**）；上傳流程同 Location 照片（`POST /api/uploads` → `uploads` volume）。列表縮圖仍只顯示主圖。

### 修正（10-27 後續）

- **收條列印冇 logo**（`b368a8d`）：之前寫完列印頁即刻 `print()`，logo 未載入就印咗空白。改用發票同一套流程：logo 轉 data URL 嵌入 → 等圖片 decode → 喺列印視窗內呼叫 `print()`。共用 helper 搬去 `utils/printWindow.ts`。

### 文件（10-27 後續）

- 文件整併：只留 README、CHANGELOG、`docs/PROJECT-HANDBOOK.md`；舊設計／審查紀錄移到 `docs/archive/`。
- 手冊 §5 新增 **#M25**：上傳圖片未納入 `backup.sh` 備份（待做）。

### 部署（10-27 後續）

- 兩台伺服器跑 `sudo ./update.sh` 即可（compose／`.env` 冇改）；API 啟動會自動跑 Migration 049（只加一個可空欄位）。

## [main-279495c] - 2026-10-27

推翻 2026-09-04「ERP／庫存唔喺本 repo 做」決定（~~#F1~~）：**Inventory 模組**喺本 repo 落地，runtime feature flag `INVENTORY_ENABLED` 把關（預設 `false`）。已部署（2026-10-27）：測試伺服器（Lightsail `Ubuntu-testing-deploy`）`INVENTORY_ENABLED=true`；生產（`Ubuntu-Aqua-Attendance`）保持關。

### 新增（Inventory）

- **API — Inventory 模組**（全部喺 `/api/inventory/*`，flag 關時全部回 404）：
  - Stock core：categories、items（單圖）、stocks、movements、transfers、stocktakes、CSV 匯出
  - Purchasing：suppliers、purchase orders、goods receipts、purchase returns
  - Sales：customers、sales orders（可出 proforma）、delivery orders
  - Invoicing：inventory invoices、receipts、credit notes；發出 invoice 時扣庫存；DO 係 invoice 嘅子單；流程 SO → invoice → DO
  - Reports、dashboard、低庫存提示（alerts loop；要 `INVENTORY_ENABLED` 同 `INVENTORY_ALERTS_ENABLED` 都係 true 先跑）
- **API — `GET /api/features`**：公開、免登入，回 `{"inventory": bool}`。Web image 兩邊伺服器共用，所以 flag 係 runtime 問 API，唔係 build-time 烘焙。
- **Web — `useFeatureFlags` composable**：單飛 fetch `/api/features`；`filterNavByFeatures()` 喺 flag 關時收埋側欄 Inventory 群組；router guard 將 `/attendance/inventory/*` 導返 dashboard。
- **Web — `GlobalConfirmDialog`** 掛喺 App.vue（inventory 頁用）。
- **測試**：`tests/test_feature_flags.py`（features endpoint + flag 關時 404）。

### 變更（Inventory）

- `AttendanceConfirmDialog`（全站共用）標題左邊加咗 tone icon，行為不變。
- Router `beforeEach` 轉 async（等 feature flags 載入）。

### 部署（Inventory）

- `deploy/docker-compose.prod.yml`：`api.environment` 加 `INVENTORY_ENABLED: ${INVENTORY_ENABLED:-false}`。`deploy/` 檔案係手工複製上伺服器——要開 flag 嗰台機需手加 compose 行 + `.env` 設 `INVENTORY_ENABLED=true`；生產唔使郁（預設關）。
- Migration **042–048**（Alembic head **048**）：全部新表，冇改現有表；FK 只指 `users`／`locations`／`units`；獨立派號表 `inventory_counters`。
- 驗證：`curl -s http://localhost/api/features` → `{"inventory":true|false}`。
- 回滾：image tag `sha-16b8856`（上一個 main）。
- API 測試：**430 passed**。

### 已部署（2026-10-27）

- CI 同 Publish container images（279495c）兩邊都 green。
- Testing（`Ubuntu-testing-deploy`）：`git pull` 更新 compose（該機係 `~/juku-attendance` 嘅 git clone）+ `.env` 設 `INVENTORY_ENABLED=true` → `/api/features` 回 `{"inventory":true}`，側欄見 Inventory。
- Production（`Ubuntu-Aqua-Attendance`）：部署前 backup、`update.sh` → `/api/features` 回 `{"inventory":false}`、`/api/inventory/items` 回 404、`alembic current` = `048 (head)`。瀏覽器抽查已確認：側欄無 Inventory，Courses／Invoices／Receipts／Credit Notes／Payroll 頁正常。

---

## [2026-10-02]

- **#M22 已做**：同一學生同一 SKU 改為只鎖一筆 `active`（partial unique `uq_course_enrollment_unit_sku_active`，Migration `a4e8c1d9b6f2`）；離開後再 Join 開新報名，Back in class 重開舊報名。
- Courses 名冊：**Renew**（月費有結束日）／**Set end**（月費 Ongoing）；結束日過後自動 Leave（`completed`）。
- 員工**自助報更**（Migration `b7c1e9a4d2f6`）：員工編號 + 6 位 PIN 登入 `/staff/shifts` 交申請，admin 批准先入正式 `shifts`；`shift_requests` 表＋`staff_profiles.shift_pin_hash`。
- Alembic head：**b7c1e9a4d2f6**。

## [2026-09-24]

- Credit Notes 獨立頁（`total < 0` 發票）；退款單列印（REFUND REQUEST + REFUND ACKNOWLEDGEMENT）。
- `tuition_invoices.payable_to_name`／`payee_name`（d4b8e2a1c7f0，Paid 後仍可改）。
- 收條編號改手打（`receipt_no` 由職員輸入）；`GET /api/uploads/{key}` 改公開讀取。
- Alembic head：**d4b8e2a1c7f0**。

## [2026-09-22]

- 未收款發票可 Edit 且保留報名連結；Paid 之後用 credit note；作廢單／作廢收條 Remove 後可重用編號。
- Courses 班次表顯示 In class 人數。

## [2026-09-17]

- 手動發票不再受「一人一期一單」限制（`(unit_id, period_start, period_end)` 改 partial unique index，僅 `kind='tuition'`；b8f2c4d6a1e9）。
- 發票 PATCH 至 `void` 即時清 `enrollment_purchases.billed_invoice_line_id`（「未出單」只有一個判斷式）。
- drop `course_enrollments.purchased_quantity`（c3e7a95b2d10）；堂數單一來源 = `enrollment_purchases`。
- 測試：全套 **164 passed**。Alembic head：**c3e7a95b2d10**。

## [2026-09-15]

- 手動發票落庫（`kind=manual`、可結算堂費 `purchase_ids`）；發票編號改每中心系列（`location_id` + `invoice_counters`，f5d44789754d）。
- 堂費改由 `enrollment_purchases` 追蹤（7d340d0ce7de），Generate 出未出單購買；購買價可空、出單時先定（a1c9e4d7f2b3）。
- 發票行 `staff_name` 快照（bfb6cd4eb3b9）；發票列印已做。
- Alembic head：**a1c9e4d7f2b3**。

## [2026-09-04]

- 堂費（per_session）改為報名時輸入 `purchased_quantity` 一次性收費（Migration 038），不再按出勤∩上課日計算；#M23 失效。
- ~~ERP／庫存確認不在本 repo 做，是獨立新專案（#F1）~~——2026-10-27 已推翻（見 `[main-279495c]`）。
- Alembic head：**038**。

## [2026-08-28]

- SKU `meeting_weekdays` 上線（Migration 037）；堂費 Generate 按上課日∩出勤計堂（後於 2026-09-04 改一次性收費）。
- Alembic head：**037**。

## [2026-08-27]

- SKU `billing_unit`（035）與學費發票（036）上線：`tuition_invoices`／`tuition_invoice_lines`，按月從有效報名產生草稿，行項目快照價錢。
- 後端測試約 95 個 `test_*`。Alembic head：**036**。

## [2026-08-04]

- 課程資料模型上線：`course_spus`／`course_skus`／`course_enrollments`（Migration 034）。
- 修正產品定位（非僅補習班；多據點已上線）。

## [2026-08-03]

- 出勤端點 `unit_type` 白名單檢查（#M19）：`ATTENDANCE_ELIGIBLE_TYPES = {"staff","student"}` defense-in-depth。

## [2026-07-28]

- product → unit 重構審計完成；#M20 個人資料欄位搬移至 profiles 完成（`f8e65b7cf82b` + `033`）；#M21 legacy constraint/index 名稱待清理。

## [2026-07-21]

- 後端架構審查：**午休未扣除**列為新 High 缺口（#H6）；新增 #M15–#M18（Summaries/Payroll 相依、Generate 競態、`attendance_status` 一致性）。

## [2026-07-17]

- 釐清 **auto checkout 非完整自動版**（有手動 Day-end + Generate 回填，**無** 23:59 cron／無 00:00 status 重置）— #M14。

## [2026-07-10]

- Summaries / Payroll 重構完成（主從式 UI、overview 聚合、Generate upsert、薪資率計算、seed bulk 測試資料）；多項 Medium/Low 問題修復。

---

## Release 2026-07 — Summaries / Payroll 重構

### API（2026-07）

| 區域 | 變更 |
| ------ | ------ |
| New | `POST /api/attendance-summaries/generate` — 從 events 計算並 upsert 每日彙總 |
| New | `GET /api/attendance-summaries/overview` — unit × 月份聚合（含工時、天數） |
| New | `POST /api/payroll-records/generate` — 從 summaries 聚合薪資記錄 |
| Enhancement | `GET /api/payroll-records` — 新增 `year`/`month`/`unit_type`/`status` 篩選 |
| Enhancement | Payroll generate 依 `staff_profiles` 薪資率計算 `base_salary`/`overtime_pay`/`gross_pay`/`net_pay` |
| Enhancement | 員工可設定 `commission_rate`（0–100%）；Generate 按發票級 Tutor 匹配（`tutor_unit_id` 優先，舊單 fallback 名字）**收款月**內已收發票，扣除 credit note 後將分成寫入 `commission_pay`；比例由 `commission_rate_snapshot` 凍結；`GET /payroll-records/{id}/commission-detail` 提供明細 |
| Enhancement | `payroll_records` 凍結 `hourly_rate_snapshot`/`ot_multiplier_snapshot`（防歷史污染） |
| Enhancement | Generate 寫入 audit log（`DATA_EXPORT`） |
| Migration | `026_add_slots_and_pay_rates.py` — slots + 薪資率欄位；`032_rename_products_to_units.py` — product → unit 重新命名 |

### Web（2026-07）

| 區域 | 變更 |
| ------ | ------ |
| New | `/attendance/summaries` — 主從式頁面（總覽 → 每日明細） |
| New | `/attendance/payroll` — 主從式頁面（月度薪資 → 明細） |
| Enhancement | Unit 表單 Compensation 區新增 `Commission / sharing` 開關與可編輯比例（開啟時預設 70%） |
| Enhancement | Payroll Generate 提示 Tutor 找不到員工或同名不唯一的 commission warnings |
| Enhancement | Summaries：月份切換、Type 篩選（預設 Staff）、Generate、統計卡 |
| Enhancement | Payroll：狀態流程（draft → calculated → approved → paid）、Approve/Pay 動作 |
| Enhancement | Generate 成功提示（區分首次/重算/無事件/seed 既有資料） |
| Enhancement | Payroll 明細直接讀取 `attendance_summaries`（與 Summaries 同資料源） |

### Seed 資料（2026-07）

| 資料集 | 月份 | 說明 |
| -------- | ------ | ------ |
| `SEED_SUMMARIES` | 2026-05 | 固定少數列 |
| `build_bulk_summary_rows` | 2026-06、2026-07 | 大量隨機模式（`calculation_method = "seed"`） |

---

## Release 2026-06 — 後端大量修復 + 多型 Profile

### API（2026-06）

| 區域 | 變更 |
| ------ | ------ |
| Critical | StaffProfile 多重外鍵歧義修復（`foreign_keys` 明確指定） |
| Critical | profile 關係 `uselist=False`（一對一映射修正） |
| Migration | `employment_type` 從 `units` 遷移至 `staff_profiles`（`e350a1e954db`） |
| New | `staff_profiles` / `student_profiles` CRUD 端點 |
| New | `notifications` CRUD + 標記已讀 |
| New | `audit_logs` 查詢端點（superadmin） |
| New | `auto_checkout` **手動**觸發端點（`POST /api/auto-checkout/run`；**非**已上線排程，見 [docs/PROJECT-HANDBOOK.md](docs/PROJECT-HANDBOOK.md) §5 #M14） |
| New | OT 計算服務（`services/overtime.py` — 15 分鐘槽） |
| Enhancement | Rate limit 改用 Redis backend（多副本安全） |
| Enhancement | `notification.extra_data` 改 JSON 型別 |
| Enhancement | attendance 作廢端點（`voided_at`） |
| Enhancement | audit_log 寫入 helper，接線關鍵操作 |
| Migration | 001–033（含 `attendance_summaries`、`payroll_records`、slots、薪資率；032/033 於 7 月完成 product→unit 與 profile 欄位對齊） |

### Web（2026-06）

| 區域 | 變更 |
| ------ | ------ |
| New | Notifications 頁面 |
| New | Audit Logs 頁面（superadmin） |
| Enhancement | Staff/Student profile 編輯整合進 Unit 頁面 |

---

## Release 2026-05 — Web polish + dashboard stats

Ship checklist for `main` → GHCR → Lightsail（`deploy/update.sh`）。

### Web（attendance admin）（2026-05）

| 區域 | 變更 |
| ------ | ------ |
| P1 | Login `?to=` redirect；`formatApiError` on load errors |
| P1 | Dashboard today event total via `X-Total-Count` |
| P2 | UserProfile attendance menu；Web Scanner（QR dialog entry only） |
| P2 | Shared `DialogFooter`；dialog 統一 P1–P3 |
| P3 | Unit checked-in/out filter（API + UI） |
| P3 | List pagination — units, users, locations |
| Fix | Dashboard check-in/out counts — `GET /api/attendance/stats` |
| Refactor | `locations.vue` split |
| Fix | Location create when Chinese name empty |
| Feature | **Staff employment type** — `part_time` / `full_time` on units |
| Feature | **QR Codes** — QR shown on each card；multi-select + **Print selected** |

### API（2026-05）

| 區域 | 變更 |
| ------ | ------ |
| New | `GET /api/attendance/stats` — aggregate day counts for dashboard |
| Enhancement | `X-Total-Count` + `attendance_status` filter on units list |
| New | Unit `employment_type`（`part_time` \| `full_time`）；list filter `?employment_type=` |
| Migration | `008_product_employment_type` — adds `units.employment_type` column |

### 部署（當時清單）（2026-05）

- CI green → Publish container images green → server `.env` 密鑰非佔位符 → GHCR login 有效 → `update.sh`。
- 部署後驗證：`/api/health` → `{"status":"ok"}`；`/api/attendance/stats` 無登入 → 403；dashboard／units／locations／QR print 抽查。
- Migration：API 啟動自動 `alembic upgrade head`（008 新增 `units.employment_type`）。
- 回滾：`.env` 將 `API_IMAGE`/`WEB_IMAGE` 指去舊 SHA tag → `pull` + `up -d`。
