# 系統更新紀錄（用戶版）

給用戶看的更新公告，最新在最上面，可以直接貼到 WhatsApp。技術細節見 [CHANGELOG.md](CHANGELOG.md)。

寫法：用戶一眼看懂，用書面語。一句寫結果，限制和例外另起一行。不寫程式怎樣判斷。畫面上的名稱用英文，跟側欄和按鈕一致，例如 Invoice、Shift、Team、Client、Service、Generate、Draft、Issue；補習社用 Location、Student、Course。CCTH 畫面用字跟 CPA 相同。`###` 只用這些短名。新公告先放「未部署」區，部署成功後才移到「已部署」區，用部署當天的日期。已部署區同一日只有一個日期。不要加【正式機】或【測試機】。每個頁面網址前面標 **CPA**、**CCTH** 或 **補習社**。三邊都有就三條都標。新改動如果取代舊句，改舊句，只留最新；未部署時先在未部署區記下，部署後才改已部署區的舊句。舊日期不必整篇重寫。改動會影響已經在用的畫面、列印或已儲存的資料時，要列出影響：哪一頁少了或多了什麼、列印變成怎樣、舊資料還在不在。不要只寫新功能。每次公告在日期下面先寫：更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

- **CPA**：<http://35.73.36.116>
- **CCTH**：<http://18.177.165.166>
- **補習社**：<http://57.180.114.85>

---

# 未部署

目前沒有待部署的更新。

---

# 已部署

## 01/01/2027

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Dashboard

**CCTH** http://18.177.165.166/attendance/dashboard

- 登入後不再顯示簽到人數、Full Log 和 Day-end checkout。
- 改為顯示 Daily Timesheet、Approvals、Shifts 等待辦數量，並可直接進入相關頁面。
- 右上角不再顯示不能用的搜尋和快捷鍵。

### Shifts

**CPA** http://35.73.36.116/attendance/shifts
**CCTH** http://18.177.165.166/attendance/shifts
**補習社** http://57.180.114.85/attendance/shifts

- 頁頂不再一次列出全部更表模板，改為 Templates 數量，點進去可搜尋。
- Add shift、格仔一撳選單和 Templates 都可搜尋模板。
- Pending staff requests 可搜尋員工、日期或客戶。
- 已排好的更表和已儲存的模板還在。

### 員工更表

**CPA** http://35.73.36.116/staff/shifts
**CCTH** http://18.177.165.166/staff/shifts
**補習社** http://57.180.114.85/staff/shifts

- Request a shift 改為可搜尋的模板清單。
- Shift Schedule 可搜尋同事姓名或編號。

### User Management

**CPA** http://35.73.36.116/attendance/users
**CCTH** http://18.177.165.166/attendance/users
**補習社** http://57.180.114.85/attendance/users

- 可按 Office login 和 Team 篩選。
- 搜尋可找到 email。
- 列表多了 Team 欄。帳號資料還在。

### Staff Management

**CPA** http://35.73.36.116/attendance/staff
**CCTH** http://18.177.165.166/attendance/staff

- 可用 Employee ID 搜尋。
- 可篩選未設 Employee ID、未設 PIN、沒有登入帳號、Office login 已關的人。

### Client Management

**CPA** http://35.73.36.116/attendance/clients
**CCTH** http://18.177.165.166/attendance/clients

- 可按 Entity Category 篩選。
- 搜尋框改為搜尋客戶。已儲存的客戶資料還在。
- 列表不再顯示 Employment 欄。

### Approvals

**CPA** http://35.73.36.116/attendance/job-management/review
**CCTH** http://18.177.165.166/attendance/job-management/review

- 可按 Team 和 Staff 篩選。

### All Timesheets

**CPA** http://35.73.36.116/attendance/job-management/all-lines
**CCTH** http://18.177.165.166/attendance/job-management/all-lines

- 可按 Team 和 AFRC Compliance Check 篩選。
- Export Excel 會跟目前篩選一齊下載。

### Engagement Master

**CPA** http://35.73.36.116/attendance/job-management/jobs
**CCTH** http://18.177.165.166/attendance/job-management/jobs

- 可按 Client 和 Entity Category 篩選。

### Audit Logs

**CPA** http://35.73.36.116/attendance/audit-logs
**CCTH** http://18.177.165.166/attendance/audit-logs
**補習社** http://57.180.114.85/attendance/audit-logs

- 搜尋會找全部紀錄，不再只找目前這一頁。

### QR Codes

**CPA** http://35.73.36.116/attendance/qr-codes
**補習社** http://57.180.114.85/attendance/qr-codes

- 改為分頁顯示。人數多時，其餘的人在下一頁。

### Services

**CPA** http://35.73.36.116/attendance/courses

- 目錄可搜尋 Service 和 Line item。

### Courses

**補習社** http://57.180.114.85/attendance/courses

- 目錄可搜尋 Course 和 Class。

### Dashboard

**CPA** http://35.73.36.116/attendance/dashboard
**補習社** http://57.180.114.85/attendance/dashboard

- 右上角不再顯示不能用的搜尋和快捷鍵。

## 31/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices
**CCTH** http://18.177.165.166/attendance/invoices

- E.CPA 列印右上角的地址和電話，改跟左下角 Information for Remittance 同一字體大小。
- ABC 和 DRJ 的列印不變。已儲存的發票資料還在。

### Daily Timesheet

**CPA** http://35.73.36.116/attendance/job-management/my-timesheet
**CCTH** http://18.177.165.166/attendance/job-management/my-timesheet

- AFRC Compliance Check 要等 Status 是 Approved，而且 HR 是 Verified，才會顯示 Pass。
- 尚未完成審批或 HR 覆核時，顯示 Pending。
- 有警示時，仍然顯示警示。

### Approvals

**CPA** http://35.73.36.116/attendance/job-management/review
**CCTH** http://18.177.165.166/attendance/job-management/review

- 新增 Role on Engagement 和 Firm Grade 篩選。
- AFRC Compliance Check 要等 Status 是 Approved，而且 HR 是 Verified，才會顯示 Pass。
- 尚未完成審批或 HR 覆核時，顯示 Pending。
- 有警示時，仍然顯示警示。

### All Timesheets

**CPA** http://35.73.36.116/attendance/job-management/all-lines
**CCTH** http://18.177.165.166/attendance/job-management/all-lines

- 新增 Role on Engagement 和 Firm Grade 篩選，合計和 Export Excel 會跟著篩選結果。
- Firm Grade 以記錄該行工時時的職級為準。
- 選擇 N/A - Non-Chargeable 會包括沒有填角色的工時。
- AFRC Compliance Check 要等 Status 是 Approved，而且 HR 是 Verified，才會顯示 Pass。
- 尚未完成審批或 HR 覆核時，顯示 Pending。
- 有警示時，仍然顯示警示。
- Export Excel 的 AFRC Compliance Check 用同一規則。
- Superadmin 可以刪除一行工時。刪除前會先確認。刪除後該行不再出現在列表，歷史仍可查看。

### Summary Dashboard

**CPA** http://35.73.36.116/attendance/job-management/dashboard
**CCTH** http://18.177.165.166/attendance/job-management/dashboard

- 新增 Role on Engagement 篩選。可以查看他人資料的人，另有 Firm Grade 篩選。
- Print / PDF 會註明所選的篩選。
- 有警示的工時仍然列在 AFRC Alerts。

### Shifts

**CPA** http://35.73.36.116/attendance/shifts
**CCTH** http://18.177.165.166/attendance/shifts
**補習社** http://57.180.114.85/attendance/shifts

- 可以建立每個 Team 都用得到的 Shift template。
- 各 Team 原有的 template 仍然只屬於該 Team。
- CCTH 已加入 39 個共用請假 template。全日是 09:00–18:00，上午是 09:00–13:00，下午是 14:00–18:00。
- Team JW 原有的 Sick Leave (Whole Day) 仍在。

### CCTH 側欄

**CCTH** http://18.177.165.166/attendance/dashboard

- 側欄不再顯示 QR Codes、Attendance Log、Summaries、Payroll、Services、Invoices、Credit Notes、Receipts。
- 直接打開這些頁面會回到 Dashboard。
- 已儲存的資料仍在。

### Client Management

**CCTH** http://18.177.165.166/attendance/clients

- 已匯入 2069 個 Client，只寫入 Client Code 和 Client Name。
- Registered location 和 Scan locations 都是 HR & Admin。Entity Category 是 Non-PIE。
- 其他欄位留空，之後可以再補。
- Excel 有一列沒有 Client Code，沒有匯入。

### 載入圖示

**CPA** http://35.73.36.116
**CCTH** http://18.177.165.166

- 打開網站時，分頁圖示顯示 E。

### 登入說明

**CPA** http://35.73.36.116/attendance/login
**CCTH** http://18.177.165.166/attendance/login
**補習社** http://57.180.114.85/attendance/login

- 辦公室登入頁寫明這是 Username 和 Password。
- 員工請用 Staff shift login，以 Employee ID 或 Staff code 加 PIN 登入。
- 辦公室登入關掉後，該頁會提示改用員工 PIN 登入。

### HR Review

**CPA** http://35.73.36.116/attendance/job-management/hr-review
**CCTH** http://18.177.165.166/attendance/job-management/hr-review

- 可以按週、Team、Firm Grade、Staff 和狀態篩選。Firm Grade 以 Staff 目前的職級為準。

### Staff Management

**CPA** http://35.73.36.116/attendance/staff
**CCTH** http://18.177.165.166/attendance/staff

- 列表新增 Firm Grade 篩選。
- 打開 Primary Approver 選單後，可以按 Team 和 Firm Grade 篩選。已選的審批人不受影響。
- 要先填好並儲存 Employee ID，才可以 Generate shift PIN 或 Reset shift PIN。
- 已有 PIN 但未填 Employee ID 的 Staff 暫時不能登入，補填並儲存後即可用原來的 PIN 登入。
- 列表新增 Employee ID 欄，未填的人顯示 Not set。已有 PIN 但未填的人，列表和表單都會顯示警告。
- 產生 PIN 時會一併顯示 Employee ID，方便交給 Staff。
- 兩位 Staff 不能使用相同的 Employee ID，只差大小寫也不可以。
- CCTH 未填 Employee ID 的 Staff，已補上電郵 @ 前面的部分。
- 說明改為員工 PIN 在員工紀錄，辦公室登入在 User Management。
- 辦公室登入關掉的帳號顯示 office login off。
- Active 會寫明停用後不能用 PIN 登入。
- CCTH 已按 Manager List 重設 Primary Approver。同一 Team 的 Staff 會交給該 Team 名單上的其他人，不包括自己。
- HR & Admin、Principal、ICD、Team Other 的 Primary Approver 已清空。
- 已經提交的 Timesheet 審批人不變。
- Kenneth Chan 不在 Staff 名單，Team D 的審批人只有 Conan Chan。

### User Management

**CPA** http://35.73.36.116/attendance/users
**CCTH** http://18.177.165.166/attendance/users
**補習社** http://57.180.114.85/attendance/users

- superadmin 可以按 superadmin、admin 或 user 篩選帳號。
- CPA 和 CCTH 另可篩選 HR reviewer。
- 關掉 Login access enabled 後，該帳號不能再用 Username 和 Password 登入辦公室頁面。
- 已連結的員工仍可用 Employee ID 或 Staff code 加 PIN 登入員工頁，申請更表和填工時。
- 要審批工時的人，仍須保持 Login access enabled 開啟。
- 列表 Office login 欄顯示 On 或 Off。
- 說明改為辦公室登入與員工 PIN 分開。

### Staff shift login

**CPA** http://35.73.36.116/staff/shifts
**CCTH** http://18.177.165.166/staff/shifts

- Staff 改用 Employee ID 和 PIN 登入，原來的 Code 不能再用來登入。Employee ID 不分大小寫。
- 原有的 PIN、Shift 和申請都還在。
- 登入後左側新增 Job Management 和 Shift 兩個按鈕，手機上這兩個按鈕在頁面上方。
- Job Management 內有 Policy Guide、Daily Timesheet 和 Summary Dashboard，可以填寫和提交自己的工時。
- 這裡只會顯示自己的工時。Approvals、HR Review、All Timesheets 和代他人填寫，仍要用帳號密碼登入。
- 沒有連結登入帳號的 Staff 暫時不能在這裡使用 Job Management，Shift 照常可用。
- 同一辦公室多位 Staff 同時登入，不會再互相影響。
- 手機 App 的 Staff 登入同樣改用 Employee ID。
- 登入頁標題改為 Staff sign in。
- 返回按鈕改為 Office sign in。
- 說明改為員工 PIN 登入，辦公室登入關掉仍可使用。

## 30/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### HR Review

**CPA** http://35.73.36.116/attendance/job-management/hr-review
**CCTH** http://18.177.165.166/attendance/job-management/hr-review

- Job Management 新增 HR Review，每位 Staff 每週一行，可以一次過 Verify 多位 Staff，也可以展開逐行處理。
- Not submitted 列出該週未提交的人。
- 只有已批准的工時可以覆核。同一週還有未批准的工時，畫面會顯示剩下多少行。
- Query 要寫原因。該行會退回給 Staff 修改，修改後要重新審批。
- 只有獲授權的 HR 和 superadmin 看得到這一頁。一般 Admin 不能再做 HR 覆核。
- HR 預設不能覆核自己的工時。

### Staff Management

**CPA** http://35.73.36.116/attendance/staff
**CCTH** http://18.177.165.166/attendance/staff

- Primary Approver 現在可以選多位，也可以選其他 Team 的人。任何一位批准即可。
- 選單分為 This team 和 Other teams，顯示 Team 和職級，可以按 Team 搜尋。沒有登入帳號的人不能選。
- 之後更換審批人，不影響已經提交的工時。
- 列表新增 Login account 欄，顯示每位 Staff 的登入帳號。
- 新增 Must submit a weekly timesheet 開關。關閉後，HR Review 不會把這位 Staff 列為未提交。
- Firm Grade / Position 改叫 Firm Grade，下面會說明這個職級能否管理 Team 的工時。Position 欄保留。
- 表單和列表的 Unit、Location 字眼改為 Staff、Team。
- 原有的審批人和 Staff 資料都還在。

### User Management

**CPA** http://35.73.36.116/attendance/users
**CCTH** http://18.177.165.166/attendance/users

- 列表新增 Linked staff 欄，顯示登入帳號連到哪位 Staff。表單裡的 Staff / Partner 也改叫 Linked staff。
- superadmin 可以為帳號開啟 HR reviewer。HR 可以查看和覆核全公司的工時，其他頁面的範圍不變。
- superadmin 可以另外開啟 Allow reviewing own timesheet，容許該 HR 覆核自己的工時。
- 開啟了 HR reviewer 的帳號只有 superadmin 可以修改。
- 已儲存的帳號和連結都還在。

### Daily Timesheet

**CPA** http://35.73.36.116/attendance/job-management/my-timesheet
**CCTH** http://18.177.165.166/attendance/job-management/my-timesheet

- 表格新增 Approver 和 HR Review 兩欄，可以看到由誰審批和 HR 覆核結果。
- 被 HR 退回的行會顯示原因。其他週有被退回的行時，頁面上方會提示，按下即可前往。
- 每行新增歷史按鈕，上方新增 Week history，可以查看誰在何時做過甚麼。更新前的操作沒有歷史紀錄。
- 別人代為修改或提交時，會顯示 Edited by 或 Submitted by。
- 已儲存的工時都還在。

### Approvals

**CPA** http://35.73.36.116/attendance/job-management/review
**CCTH** http://18.177.165.166/attendance/job-management/review

- 已批准的工時現在可以重開。把 Status 選為 Approved，勾選後按 Reopen 並寫明原因。
- 重開的行會退回給 Staff，要重新審批，原有的 HR 覆核會清除。
- HR / Admin Verified 欄改為只供查看，覆核改在 HR Review 進行。原有的 HR 狀態還在。
- 兩位審批人同時處理同一行時，以先完成的為準，另一位會收到提示。
- 每頁顯示 100 行。提交日期顯示第一次提交的日期，被退回後再交不會因此算作遲交。

### All Timesheets

**CPA** http://35.73.36.116/attendance/job-management/all-lines
**CCTH** http://18.177.165.166/attendance/job-management/all-lines

- 新增 Export Excel，匯出目前篩選的全部工時。
- 每頁顯示 100 行，不再限於 1000 行。頂部合計包括所有頁。
- HR 可以查看全公司。審批人可以查看自己的工時和交給自己審批的行。

### Summary Dashboard

**CPA** http://35.73.36.116/attendance/job-management/dashboard
**CCTH** http://18.177.165.166/attendance/job-management/dashboard

- 新增 Print / PDF，可以列印或存成 PDF。
- 列印本最後附上聲明和四個簽署欄，供紙本簽署。

### Reference Lists

**CPA** http://35.73.36.116/attendance/job-management/lists
**CCTH** http://18.177.165.166/attendance/job-management/lists

- 新增 Firm name，用於 Summary Dashboard 列印本的聲明。只有 superadmin 可以修改。
- HR / Admin Status 只可以改名，不能再新增。

### Engagement Master

**CPA** http://35.73.36.116/attendance/job-management/jobs
**CCTH** http://18.177.165.166/attendance/job-management/jobs

- 選 Engagement Partner、EQR 和 Engagement Manager 時，可以選其他 Team 的人。
- 負責審批的 Engagement Manager 或 Engagement Partner 已停用、沒有登入帳號或未填時，工時會改交 Staff 的 Primary Approver。

### 登入

**CPA** http://35.73.36.116/attendance/login
**CCTH** http://18.177.165.166/attendance/login
**補習社** http://57.180.114.85/attendance/login

- 登入次數改為按帳號計算，同一辦公室多人同時登入時較不容易被擋。
- 網絡短暫中斷時，系統會自動重試，不會立即登出。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices
**CCTH** http://18.177.165.166/attendance/invoices

- 列表欄名改為 Total / Status。上面是金額，下面是狀態。
- Receipt no. 改在展開明細的右上角顯示，例如「Paid, Receipt no. R261217」。
- 發票編號下面不再顯示 Receipt no.，要展開該行才看得到。仍然可以用 Receipt no. 搜尋。
- 明細的 Period 只顯示月份和年份，例如 12/2026。
- 明細的 Teacher 改叫 Staff，How billed 改叫 Billing，Per class 改為 One-off。
- 列印不變。已儲存的發票和收條資料還在。

### Credit Notes

**CPA** http://35.73.36.116/attendance/credit-notes
**CCTH** http://18.177.165.166/attendance/credit-notes

- 列表和明細跟 Invoices 同一套：Total / Status、Staff、Billing、One-off，Period 只顯示月份和年份。
- 列印不變。已儲存的資料還在。

## 29/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### 登入

**CCTH** http://18.177.165.166/attendance/login

- 新網站已可用。畫面用字跟 CPA 一樣，例如 Team、Client、Invoice。
- 目前只有管理員帳號。Team、Client、Staff 要自行建立。
- CPA 和補習社的網址不變。已儲存的資料還在。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices
**CCTH** http://18.177.165.166/attendance/invoices

- E.CPA 列印的 Information for Remittance 行距收窄。Authorised signature 留在第一頁簽名線下面。
- E.CPA 列印的簽名線加長。公司名靠左，Authorised signature 靠右。
- ABC 和 DRJ 的列印不變。已儲存的發票資料還在。

## 26/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

- Print version 按這張單的 Team 顯示。E.CPA 的單只出 E.CPA，ABC 只出 ABC，DRJ 只出 DRJ。
- 沒有 Team，或 Team 不是這三間，仍然用 DRJ。
- E.CPA 的列印以 ABC 為底。信頭和簽名用 Eternity CPA Limited。信頭下面沒有灰色橫線。DEBIT NOTE 放在地址下面。
- E.CPA 的 Information for Remittance 讀該 Team 的 Extra Details。未填時不會印匯款資料。
- ABC 和 DRJ 的列印不變。已儲存的發票資料還在。

## 25/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

**補習社** http://57.180.114.85/attendance/invoices

- 列表不再把發票編號和金額折成兩行。
- Status 和金額同一欄。補習社上面是狀態，下面是金額。
- Manual 標在發票編號下面。長 Team 名稱留在 Client 欄，不會蓋住 Manual。
- 右側操作改為一列兩個按鈕。
- CPA 列表不再顯示 Staff 欄。補習社仍顯示 Tutor 欄。
- 已儲存的發票資料還在。

### Credit Notes

**CPA** http://35.73.36.116/attendance/credit-notes

**補習社** http://57.180.114.85/attendance/credit-notes

- 列表欄位與 Invoices 同一套：編號下面可有 Manual，長 Team 名稱留在 Client 欄，狀態和金額同一欄，操作一列兩個按鈕。
- CPA 列表不再顯示 Staff 欄。補習社仍顯示 Tutor 欄。

## 21/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

**補習社** http://57.180.114.85/attendance/invoices

- Staff 只列出 Scan locations 包含這張單 Team 的人。已填在舊單上的名字仍然保留。
- Client 改按 Scan locations 搜尋。登記在別的 Team、但可在目前 Team 掃描的客戶可以搜到。
- 按 Paid，列表只留已付款的單。按 Bills 或 Invoice amount，回到全部。按 To collect，仍然只留未收款的 Draft 和 Issued。
- 已儲存的發票資料還在。

### Credit Notes

**CPA** http://35.73.36.116/attendance/credit-notes

**補習社** http://57.180.114.85/attendance/credit-notes

- Client 和 Staff 同樣按這張單 Team 的 Scan locations 列出。
- 按 Credit notes，列表回到全部。

### Shifts

**CPA** http://35.73.36.116/attendance/shifts

**補習社** http://57.180.114.85/attendance/shifts

- Start 和 End 可以打時間，例如 9:00 或 1600。離開欄位後會補成 24 小時制，例如 09:00 或 16:00。字母不能留在欄位裡。
- 欄位右側的時鐘可選小時和分鐘，只有 00 至 23，沒有上午或下午。
- 已儲存的更表時間不變。

### Policy Guide

**CPA** http://35.73.36.116/attendance/job-management/guide

- Regulatory purpose 改跟 Excel 第 1 節的原文，補回之前漏掉的字。

---

## 19/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

**補習社** http://57.180.114.85/attendance/invoices

- 上面的統計數字會跟目前篩選一起變。搜尋或選客戶之後，數字只計列出的單。
- 篩選列加了客戶欄，可輸入編號或名稱。Search 仍然可用。CPA 這欄叫 Client，補習社叫 Student。
- 按 To collect，下面列表只留未收款的 Draft 和 Issued。
- 加了 Export，下載目前列出的單。沒有列出的單不會下載。
- CPA 列表改用 Date 的 From 和 To，並有 Today、This week、This month 等快捷。打開頁面預設本月。Generate 旁邊仍要選 Bill month。
- 補習社列表仍然用月份，沒有改成 Date 由至。
- 已儲存的發票資料還在。
- ABC 和 DRJ 列印時，有說明但金額是 0 的明細，Amount 留空。不再印 `-`。Total 仍印數字。
- ABC 的 Remark 2 用 8.5pt，行距跟 This debit note is due on presents. 一樣。

### Credit Notes

**CPA** http://35.73.36.116/attendance/credit-notes

**補習社** http://57.180.114.85/attendance/credit-notes

- 從已付款的 Invoice 開 Credit note 時，會帶入該單的客戶和明細，並顯示原發票編號。
- New credit note 可以選原發票，也可以不選。
- Credit note 和原發票仍是兩張單。原發票的金額和狀態不變。舊的 Credit note 沒有原發票編號。
- 列印時，有連結的 Credit note 會印原發票編號。
- 新開的 Credit note，Price 跟原單一樣，Qty 改為負數，例如 -1。Total 仍是負數。
- 已儲存的舊 Credit note 不變，仍是負數 Price、正數 Qty。

### Shifts

**CPA** http://35.73.36.116/attendance/shifts

**補習社** http://57.180.114.85/attendance/shifts

- 新增或修改更表、模板時，Start 和 End 改為 24 小時制，例如 18:00。不再顯示 AM/PM。
- 員工申請更表的 Start 和 End 也改為 24 小時制。
- Location 的營業時間輸入這次沒有改。

## 17/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

- ABC 列印的簽名公司名改用 Times New Roman。字的大小和簽名線的距離不變。
- DRJ 列印的頁尾留在第一頁。明細很多、一頁放不下時，仍會有第二頁。

## 16/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

- ABC 列印改用 Times New Roman，字體加大，行距拉開。DEBIT NOTE 標題再加大。信頭下面加一條灰色漸層橫線，在 DEBIT NOTE 上面。Amount 欄闊 34mm，總額和明細同一字級。明細上下的空行是半行。Total 上面有一條橫線。This debit note is due on presents. 和付款說明之間多空一行。
- ABC 和 DRJ 的 Remark 1 印在明細空行之前。明細最後多空一行。
- ABC 的 Total 在明細最後一行左邊。金額在 Amount 欄，例如 HK$3,205.00。Remark 2 和到期句用較小的字。DESCRIPTION(S) 靠左。This debit note is due on presents. 上面多空半行。簽名的字和簽名線恢復成之前的大小和距離。
- ABC 和 DRJ 的付款說明寫在 Team 的 bank_invoice。舊的 invoice_payment 在改名之前仍會印。要用粗體就在字兩邊加 **。付款說明的行距比 Remark 2 疏，Remark 2 又比到期句疏。信頭的公司名、地址和電話不變。舊的分行匯款欄不再印。
- Annual return deadline 不再印。舊單已填的日期還在，但不會印出來。開單時 Remark 1 和 Remark 2 仍然留空。
- Remark 1 的下拉在文字框下面靠右，只佔選單本身的寬度，可選 Professional fee，插入 Being professional fee for the following:。Remark 2 的下拉同樣靠右，可選 Annual return reminder，再把 ________ 改成日期。不選就不會印這段。

## 14/12/2026

更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

- 已開的 Invoice 可以改 Date。列印上的日期跟這個 Date。
- Invoice no. 仍然不能改。已付款或已取消的 Invoice 不能改 Date。
- ABC 列印的簽名線留在第一頁。線的闊度跟公司名稱，名稱和線之間留空位簽名。
- Attn 的人名和地址跟公司名稱對齊。
- ABC 列印的 Attn 不再印監護人。請在 Client 填 Contact person name。沒有填就不印人名。
- 沒有銀碼的明細，Amount 留空。價錢填 0 的明細同樣留空。ABC Version 2 的 Price 和 Qty 同樣留空。
- ABC 和 DRJ 的明細都先空一行，金額貼住該項說明的最後一行。
- ABC 和 DRJ 的明細格都固定 8 行。明細多過 8 行才再加高。說明換行時行距收緊，簽名和頁尾留在第一頁。

### Client Management

**CPA** http://35.73.36.116/attendance/clients

- Client 同時顯示 School & guardian、Entity Category 和 HKEX Stock Code。客戶名單的 School / Class 欄仍然顯示 Entity / HKEX。ABC debit note 的 Attn 仍然印 Contact person name，不印監護人。舊的監護人資料還在。
- Emergency contact 改名為 Contact person。Contact person name 會印在 ABC debit note 的 Attn。補習社仍叫 Emergency contact。

## 11/12/2026

### 輸入欄

**CPA** http://35.73.36.116

- 滑鼠移到輸入欄時，游標保持可見，不會消失或變成白色

### Job Management

**CPA** http://35.73.36.116/attendance/job-management/guide

- 側欄 Staff Management 下面新增 Job Management，用來記錄每日工時和審批，格式跟 AFRC Daily Timesheet Excel 一樣
- 先看 Policy Guide。What to do 分頁按步驟說明要按哪一頁
- 各頁表格的第一欄是 Status，欄寬只包住狀態標籤。狀態下面的備註會換行，不會把這一欄拉寬。日期旁邊有 Today、This week、Last week、This month 等快捷按鈕
- 現時有一套示範資料可以試用，之後會刪除。示範資料都在 Demo Team，名稱後面有 (Demo)，Staff 和 Client 編號以 CCTH-DEMO- 開頭，Engagement 編號以 DEMO- 開頭，請不要用來記錄真實工時

### Engagement Master

**CPA** http://35.73.36.116/attendance/job-management/jobs

- 每個 Engagement 屬於一個 Client 和一個 Team。選了 Client 後，Entity Category 和 HKEX Stock Code 會自動填上
- Client 的 Entity Category 和 HKEX Stock Code 在 Client Management 的 Client 資料裡填寫。School & guardian 仍然保留。

### Daily Timesheet

**CPA** http://35.73.36.116/attendance/job-management/my-timesheet

- 先選 Staff / Partner Name，員工編號、Firm Grade 和 Primary Approver 會自動帶出。這些資料由 Admin 在 Staff Management 修改
- 一般員工只能填自己的工時。Partner、EQCR、Audit Director、Senior Audit Manager 和 Audit Manager 可以選同一 Team 的員工代填，代填的行會顯示 Entered by
- 每行填日期、Time Category、時數和工作內容。Chargeable 時間要選 Engagement、角色和審計階段
- 一週填好後按 Submit week。收費工時交給 Engagement Manager 或 Engagement Partner 審批，其他時間交給 Primary Approver
- 登入帳號要先在 User Management 連到自己的 Staff 才可以填

### Approvals

**CPA** http://35.73.36.116/attendance/job-management/review

- 列出等你審批的工時。可以 Approve，或者寫明原因後 Query 退回給員工修改
- 自己的工時不可以自己審批
- 表格欄位跟 All Timesheets 一樣。最前多一欄勾選，用來 Approve 或 Query
- Admin 打開時先看到 My teams，也就是整個 Team 的工時。Assigned to me 只看交給自己審的工時

### All Timesheets

**CPA** http://35.73.36.116/attendance/job-management/all-lines

- 以 Excel 的格式列出整個 Team 的工時，只供查看，不能在這裡審批
- 頂部顯示 EP、EQR、Manager 和 Senior & Staff 的時數，以及 Leadership %、OT、PIE 和 AFRC Alerts

### Summary Dashboard

**CPA** http://35.73.36.116/attendance/job-management/dashboard

- 跟 Excel 一樣分為 A 至 E 五部分：Time Category、OT 與 CPD 對數、AFRC Annex D 審計階段、Engagement 角色與 Leadership ratio，以及 Budget 對實際時數
- 下面保留每位員工的總結和 AFRC Alerts

## 10/12/2026

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

- DRJ 的 Invoice 列印標題改為 DEBIT NOTE。Credit Note 和 Official Receipt 的標題不變
- 右上角公司名稱和地址放大。DN NO 和 DATE 略為左移
- 明細在說明之前先空一行，明細格固定 8 行。DESCRIPTION(S) 靠左，AMOUNT 靠右。金額對齊該項說明的最後一行
- Remark 2 在 Total 左邊。Total 保持在表格右下方。付款說明在 Remark 2 下面
- Team 的付款說明裡，用兩個星號包住的字會印成粗體，例如 **DRJ Limited**

## 09/12/2026

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

- Generate 出來的 Invoice 跟隨 Service 的 Team。S001 屬於 ECPA，這張單就出現在 ECPA
- 同一個 Client 同一個月份可以有多張 Invoice，每張屬於一個 Team
- 尚未 Issue 的 Draft，再按 Generate 會搬到 Service 的 Team。已經 Issue 的 Invoice 留在原來的 Team
- 只選一個 Team 按 Generate，舊 Draft 上屬於其他 Team 的項目會保留，等那個 Team 按 Generate 才搬過去
- 只選一個 Team 按 Generate，不會把其他 Team 已 Issue 的 Invoice 列入要開 Credit Note 的提示

## 08/12/2026

### Shifts

**CPA** http://35.73.36.116/attendance/shifts

**補習社** http://57.180.114.85/attendance/shifts

- 員工忘記申請可以補交過去的日期，仍然要等辦公室批准。辦公室批准過去的更也可以

### Dashboard

**CPA** http://35.73.36.116/attendance/dashboard

**補習社** http://57.180.114.85/attendance/dashboard

- 仍在場的人改成兩行。第一行是姓名和 Team，第二行是時間和地點

### Invoices

**CPA** http://35.73.36.116/attendance/invoices

- 列印按這張單的 Team 只顯示該公司的 Version 1（Full）或 Version 2（有價錢和數量）。沒有對應 Team 時用 DRJ。
- 按 DRJ 就用 DRJ 的信頭。按 ABC 就用 ABC 的信頭
- 匯款資料跟這張單所屬 Team。Client、Attn、地址和明細仍然是這張單的資料
- 選 ABC 時，單號直接印發票編號，日期寫成 November 2, 2026
- 地址欄印在 Attn 下面，例如 (by email)
- ABC 的 DEBIT NOTE 標題有底線。簽名公司名下面有一條橫線

---

## 04/12/2026

### 申請更

**CPA** http://35.73.36.116/staff/shifts

**補習社** http://57.180.114.85/staff/shifts

- 登入畫面可以返回辦公室登入頁

### 員工

**CPA** http://35.73.36.116/attendance/staff

**補習社** http://57.180.114.85/attendance/staff

- 可以按 Team 篩選（補習社叫地點）

### 主頁

**CPA** http://35.73.36.116/attendance/dashboard

**補習社** http://57.180.114.85/attendance/dashboard

- 今天打卡只顯示時間；跨日未簽退會連日期一齊顯示
- 黃色提示收短。怎樣改簽退時間改放在名單下面

### 標誌

**補習社** http://57.180.114.85

- 側欄、登入頁、載入畫面同瀏覽器圖示改用盈達標誌。載入中的盈達標誌只會在補習社出現，CPA 載入時只有轉圈
- 手機 app 的圖示同登入標誌都係盈達，要重新安裝先見到

### 申請更

**CPA** http://35.73.36.116/staff/shifts

**補習社** http://57.180.114.85/staff/shifts

- 自己的週曆下面多一張 Shift Schedule，只顯示自己 Team 已確認的更，包括同事
- 這張表只能看，不能加更、不能改、不能匯出

### 列印更表

**CPA** http://35.73.36.116/attendance/shifts

**補習社** http://57.180.114.85/attendance/shifts

- 每人一張的工時表改名 Time Record Sheet
- 欄位是 Date、Shift、Client ID、Time、Location (ENG)、Hour (*)、Note
- Date 印星期和日期。Client ID 有編號印編號，沒有就印名稱
- 七欄收窄，A4 直向可以一頁放完

### 發票

**CPA** http://35.73.36.116/attendance/invoices

- 開單只留 Add line 和 Space。Add line 留空會印成一整行空白；打了字就係一項費用。Space 是兩項中間的半行空隙
- 加了之後可以拖去兩項中間
- 發票頁上面四格卡片不再顯示公司名稱，只留月份

**補習社** http://57.180.114.85/attendance/invoices

- 發票頁上面的卡片不再顯示地點名稱，只留月份

### 服務

**CPA** http://35.73.36.116/attendance/courses

- 服務表在 Name 同 Subject 之間加 Team，可以看出每行屬於哪一隊

---

## 03/12/2026

### 地點卡片

**補習社** http://57.180.114.85/attendance/locations

**CPA** http://35.73.36.116/attendance/locations

- 英文名同中文名太長會自動換行，最多兩行，不會再蓋住右邊的小標誌

### 糧單

**補習社** http://57.180.114.85/attendance/payroll

**CPA** http://35.73.36.116/attendance/payroll

- 有分成嘅員工，列印糧單會加第二頁佣金明細：已收款發票、Credit Note、等待付款
- 冇分成嘅員工仍然只印一頁糧單
- 糧單最上面公司名同 PAYROLL SLIP 字體大小一樣

### 申請更

**CPA** http://35.73.36.116/staff/shifts

**補習社** http://57.180.114.85/staff/shifts

- 可以選客戶。先選地點（CPA 叫 Team），喺 Client 輸入編號或名稱，再從名單揀
- 打了名單沒有的字不能提交。留空可以提交
- 客戶欄在 Notes 下面，同 Close 同一行
- 申請同已批核的更會顯示客戶編號同名稱

### 更表

**CPA** http://35.73.36.116/attendance/shifts

**補習社** http://57.180.114.85/attendance/shifts

- 新增或修改更時，客戶欄在 Notes 下面，同 Cancel 同一行
- 只可以選這個地點已有的客戶（CPA 叫 Team）。不選也可以儲存
- 週格會顯示客戶編號同名稱

### 地點附件

**補習社** http://57.180.114.85/attendance/locations

**CPA** http://35.73.36.116/attendance/locations

- 附件可以選去年全年、今年全年，同埋明年 1 月
- 再早過去年 1 月的檔案會自動刪除

## 02/12/2026

### 客戶匯入

**CPA** http://35.73.36.116/attendance/clients

- 預覽會寫明每個數字的意思：新客戶、同一編號會更新、不匯入、問題列、名稱被切斷、編號或電話有問題。可以篩選全部、錯誤或警告。有錯誤時先顯示錯誤

### 地點相片

**CPA** <http://35.73.36.116/attendance/locations>

**補習社** <http://57.180.114.85/attendance/locations>

- 卡片上的大圖如果打不開，會改顯示標誌，不會再出現破圖

## 01/12/2026

### 客戶匯入

**CPA** http://35.73.36.116/attendance/clients

- Client Management 可以上傳 DRJ 的客戶 Excel
- 新客戶的 Team 是 DRJ，掃描地點是 DRJA 和 DRJ
- 已經有同一個客戶編號就更新名稱、電話、地址；有聯絡人才改備註
- 公司名如果在第 39 個字被切斷，預覽會標出來，仍然匯入
- 舊名單的結餘不會匯進來

### 手機 App

**CPA** <http://35.73.36.116>

**補習社** <http://57.180.114.85>

- 手機 App 分兩個，可以同時安裝。CPA 叫 AQUA ERP，補習社叫 AQUA Attendance
- 說明頁的版本會寫 CPA 或補習社

### 地點相片

**CPA** <http://35.73.36.116/attendance/locations>

**補習社** <http://57.180.114.85/attendance/locations>

- 編輯視窗的 Photos：圖會置中，可以拖圖上去。點圖或按 Preview 可以放大看
- superadmin 的 Attachments 同樣可以點圖放大，再下載
- CPA 這一頁叫 Team Management，做法一樣

### 標誌

**CPA** <http://35.73.36.116>

**補習社** <http://57.180.114.85>

- 瀏覽器分頁圖示同側欄標誌改成新的 E 標誌。補習社同 CPA 都係咁

### 發票

**CPA** <http://35.73.36.116/attendance/invoices>

- 只限 CPA。上面四格改成 Bills、Invoice amount、Paid、To collect
- Invoice amount 是這個月未取消的發票合計。取消的單不計入
- 補習社仍然是 To collect、Paid、Drafts、Bills

### 出勤彙總

**CPA** <http://35.73.36.116/attendance/summaries>

**補習社** <http://57.180.114.85/attendance/summaries>

- 店長按 Generate 只會重算自己 Team 的人，不會再改到其他 Team
- 上面的合計只計自己 Team。superadmin 照舊看全部
- 兩個人同時按 Generate，後按的會見到「Another Generate is already running」，等一陣再按。薪資同發票的 Generate 都係咁

### 改登入密碼

**CPA** <http://35.73.36.116/attendance/users>

**補習社** <http://57.180.114.85/attendance/users>

- 新密碼太長（大約超過 72 個英文字，或 24 個中文字）會叫你改短啲

---

## 29/11/2026

### 登入

**CPA** <http://35.73.36.116/attendance/login>

**補習社** <http://57.180.114.85/attendance/login>

- 用緊大約 30 分鐘不會再被彈去登入頁。補習社同 CPA 都係咁

### 改登入密碼

**CPA** <http://35.73.36.116/attendance/users>

**補習社** <http://57.180.114.85/attendance/users>

- 打錯而家的密碼，會留在這個視窗並顯示錯誤，不會登出。補習社同 CPA 都係咁
- 改成功之後仍然登入住，下次先用新密碼

### 申請更

**CPA** <http://35.73.36.116/attendance/shifts>

**CPA** <http://35.73.36.116/staff/shifts>

**補習社** <http://57.180.114.85/attendance/shifts>

**補習社** <http://57.180.114.85/staff/shifts>

- 補習社同 CPA 都係咁。批核前，待批清單看得到 Notes
- 批核之後，更表和員工自己的更頁都看得到這句 Notes
- 被拒的申請，員工可以在自己的更頁刪走。批核人看不到已拒絕的申請

### 發票

**CPA** <http://35.73.36.116/attendance/invoices>

**補習社** <http://57.180.114.85/attendance/invoices>

- 補習社同 CPA 都可以只按 Save，不必列印。Save 是淺紫色
- CPA 的 Save & print 會問版本。補習社直接列印，不問版本
- 其餘只限 CPA。補習社的發票視窗和列表不變
- 手動發票按 Esc 會關閉，未儲存的內容會放棄
- 新增項目時，堂費顯示 One-off
- 價錢欄加闊，可以打負號加 6 位數字
- Remark 1、明細、Remark 2 會貼住。明細多了，Remark 2 先跟住向下
- 發票列表每一行顯示開單日期，例如 2026-11-28，不再顯示成個月
- 補單標籤改到狀態下面一行

---

## 27/11/2026

### 改登入密碼

<http://3.114.114.143/attendance/users>

- 右上角自己的名字，揀 Change password。User Management 右上角都有 Change my password。一般員工冇呢頁，用右上角就得
- 要先打而家用緊的密碼，再打新密碼兩次
- 改完要用新密碼登入。改唔到其他人的密碼

### 申請更

<http://3.114.114.143/staff/shifts>

- 員工申請更時可以填 Notes。批核之後這句備註會留在正式更。補習社同 CPA 都有

### 計費

<http://3.114.114.143/attendance/courses>

- 只限 CPA。堂費全部改叫「One-off (一次性)」，包括 Billing 欄、計費下拉和提示
- 補習社仍然顯示堂費

### 發票

<http://3.114.114.143/attendance/invoices>

- 只限 CPA。補習社的發票視窗和銀碼不變
- 手動發票每一行左邊可以拖，或者按上下箭嘴，改顯示次序
- Job 可以留空。空白不會彈出建議。開始打字才列出已有名稱。打新字只留在這一行，不會問要不要加入 Team 清單
- 發票視窗改成全螢幕。明細佔中間的空白，下面的按鈕保持在底
- Job 顯示完整名稱，例如 OT - 6 months，不會縮成 OT ...
- 明細欄會換行，長描述看得到，最多 255 字
- 價錢和數量可以填 0
- 負數銀碼不再用減號，改為括號，例如 (HK$800.00)。發票、收據、薪資和列印都一樣。金額 0 仍然印 `-`

## 24/11/2026

### 【測試機】superadmin、admin、user 點分

<http://3.114.114.143/attendance/users>

角色名稱三邊都係 superadmin、admin、user。補習社畫面寫地點、學生；CPA 寫 Team、Client。下面用 Team 來講，補習社就係地點。

**superadmin**（整體帳號，類似 IT support）

- 睇到全部 Team，唔使指派
- 開帳號、改角色、指派每個帳號可以睇邊啲 Team
- 可以刪 Team、刪登入帳號、睇 Audit Logs

**admin**（一個 Team 的負責人，可以負責多過一個 Team）

- 只睇到被指派的 Team。可以處理客戶、出席、QR、發票、收據、服務、更表同薪資
- 可以計薪、批核、出糧，亦可以刪自己 Team 的薪資紀錄。其他 Team 的薪資睇唔到、刪唔到
- 可以為自己的 Team 開 user 帳號，以及改資料、改密碼、停用登入
- 不能開 admin 或 superadmin，不能刪帳號。這個 user 如果仲屬於其他 Team，那些指派會保留
- 不能睇 Audit Logs，不能刪 Team

**user**（日常操作）

- 只睇到被指派的 Team。可以開、改、作廢、刪除客戶、出席、QR、服務、發票、收據
- 睇唔到薪資、時薪同分成。更表管理、員工管理、帳號頁同 Audit Logs 都入唔到

**未指派**

- admin 同 user 未指派 Team 仍然可以登入
- 每頁會顯示「未指派 Team，請聯絡 superadmin」（補習社係「未指派地點，請聯絡 superadmin」）
- 指派之前睇唔到任何 Team 的資料

**其他**

- 服務、發票 Job、更表模板而家每個 Team 各有一份。舊資料已複製到每一個現有 Team。新 Team 由空白開始
- 每個 Team 的 line item 編號已改回原本編號，唔會再喺後面加 Team 編號
- 就算知道報名編號或員工編號，都唔可以改另一個 Team 的報名，亦唔可以睇另一個 Team 的員工薪資
- 發票頁唔揀 Team 就出單時，只會出自己被指派的 Team。其他 Team 唔會被出到
- 手機 PIN 登入不變，仍然只睇自己的更
- 正式機未改。更新正式機之前要先備份

## 23/11/2026

### 【測試機】年費、收據版面、發票 JOB

<http://3.114.114.143/attendance/courses>

- 服務可以揀年費。有開始日期就每年在那一個月出一次；沒有開始日期就在 1 月出
- CPA 開發票時，每一行的 Period 改叫 Job。開始打字才列出已有名稱，選了就直接用。打新字只留在這一行。刪除項目會再問一次，只影響這個 Team。補習社的月份欄不變
- 服務揀了年費之後，價錢下面會寫明每年出一次，在開始的那一個月（沒有開始日期就在 1 月）
- 收據列印跟借項通知單同一種版面
- 側欄的 Inventory 先收起，之後會拿掉
- 正式機的月費、堂費、收據和月份欄不變

## 20/11/2026

### 【測試機】Team 聯絡人可以寫五行

<http://3.114.114.143/attendance/locations>

- 新增或編輯 Team，Contact 分頁的 Contact Person 變成 5 行，可以分行寫多過一個聯絡人
- 正式機的地點聯絡人仍然是一行

## 18/11/2026

### 【測試機】CPA 發票加 Remark、幣種同列印版本

<http://3.114.114.143/attendance/invoices>

- 開發票／改發票有兩個備註：Remark 1 印喺 DEBIT NOTE 標題下面，Remark 2 印喺明細表下面，冇填就唔印
- 發票可以揀幣種：HKD、USD、CNY、EUR、GBP、SGD、JPY，列印、發票列表、收條都會跟返嗰張單嘅幣種
- 列印金額係 0 嘅項目同總額會顯示 `-`
- 列印前會問用邊個版本：Version 1 Full（描述同金額）、Version 2（描述、單價、數量同金額）
- 發票列表上面嘅金額合計會按幣種分開顯示，例如 HK$9,000.00 · US$500.00
- 一張收條只可以收同一個幣種嘅發票，揀咗唔同幣種會提示，要分開開收條
- 員工分成只按 HKD 發票計入出糧；其他幣種嘅分成會另外列出（例如 Commission (USD)），唔會加入總薪金，薪資單都會列出
- 正式機唔變

## 17/11/2026

### 【測試機】CPA 人員頁拆成 Client 同 Staff

<http://3.114.114.143/attendance/clients>

- 側欄 Unit Management 拆成 Client Management 同 Staff Management
- 學生相關用字改成 Client，包括「學生」
- 正式機仍然係一個 Unit Management

### 【測試機】CPA 發票付款字可以跟 Team 改

<http://3.114.114.143/attendance/locations>

- CPA 借項通知單的圓形 logo、信頭同頁尾都係 DRJ 的圖，版面跟公司樣稿
- Extra Details 可以加 `invoice_payment` 改付款方法。唔寫，付款方法就留空
- 借項通知單 BILL TO 名稱一行、地址下一行，地址太長會在逗號後面換行，同一段地址不會被拆開，名稱不附編號，單號係「客戶編號/單號/年份」，日期係日/月/年
- 正式機的學費發票不變

## 13/11/2026

### 【測試機】CPA 課程頁改叫 Service，班次改叫 Line item

<http://3.114.114.143/attendance/courses>

- CPA 品牌側欄同課程管理頁的 Course 會顯示做 Service，Class 會顯示做 Line item。新增 Service 時，Subject 叫 Group、Chinese name 叫 Name、English name 叫 Sub-name。新增 Line item 時，Chinese name 叫 Name、English name 叫 Sub-name、Campus 叫 Team、Teacher / staff 叫 staff。名冊標題叫 Recurring Service。Join a student 叫 Enrollment，Student 叫 Client，Find student 叫 Find Client。狀態只顯示 Active 或 Inactive。發票頁標題叫 Invoices，帳單表 Student 叫 Client，地點選擇叫 Team，All locations 叫 All Teams。帳單表 Tutor 叫 Staff。手動發票的 Student name 叫 Client、Tutor 叫 Staff、Location 叫 Team、Month 叫 Period、Add a class 叫 Add Item。價錢可以填 0。收據同新增收據的 Location 叫 Team、Student 叫 Client、All locations 叫 All Teams、Month 叫 Period。正式機仍然係原本用字。

### 【測試機】QR Codes 可以按地點篩

<http://3.114.114.143/attendance/qr-codes>

- QR Codes 頁多咗 Location，可以只睇某個地點註冊嘅學生同員工，再揀選列印

### 【測試機】學費發票同課程表睇到長名

<http://3.114.114.143/attendance/invoices>

<http://3.114.114.143/attendance/courses>

- 學費發票列表嘅學生名同課程名闊咗，長公司名、長班名可以顯示兩行
- 課程管理入面班次表嘅名稱欄闊咗，右邊唔會再留一截空位

### 【測試機】CPA 發票：長編號同借項通知單

<http://3.114.114.143/attendance/invoices>

- CPA 品牌可以手打 `202611001` 呢類較長發票編號
- CPA 列印改為 DRJ 借項通知單（Bill To、編號、日期、描述、金額、總額跟張單；公司地址同付款方法係固定）
- 開新手動發票仍然係一行，可以加到 100 行
- 正式機（aqua）發票版面同編號上限冇變

## 12/11/2026

### 【測試機】中文名唔再必填、地點卡片同單據金額

<http://3.114.114.143/attendance/inventory/items>

- 倉庫、品牌、分類、貨品、供應商、客戶新增時，**中文名唔再必填**，填英文名都得（中英文最少填一個）；淨係填英文名嘅話，系統會用英文名當中文名顯示
- 地點卡片嘅 logo 背景改為白色，睇得清楚啲
- 採購單、銷售單、發票等單據入面嘅金額唔會再斷行

## 10/11/2026

### 【測試機】收貨單可以改日期同備註

<http://3.114.114.143/attendance/inventory/goods-receipts>

- 補舊單填錯收貨日期？**Draft** 收貨單撳右上角 **⋮ → Edit date & notes**，改完撳 **Save** 就得
- 收貨單詳情而家會顯示備註
- 補舊收貨單 Confirm 之後，庫存異動紀錄會顯示實際收貨日期，報表亦會跟實際日期計
- 新增收貨單時，Receipt date 下面有提示：補舊單請填實際收貨日期
- 已經 Confirm 咗嘅收貨單唔可以直接改；日期錯咗就 **Void** 再重新開過一張

### 【測試機】Inventory 貨品頁改版：New item、多個規格、Categories & Brands

<http://3.114.114.143/attendance/inventory/items>

<http://3.114.114.143/attendance/inventory/categories>

- 貨品頁改成「一行一件貨」；有多個規格嘅貨品可以撳左邊箭咀展開，睇到每個規格（Variant）嘅 Sale price、Cost price、Barcode 同 Stock
- 右上角撳 **New item**：填 Name、Code、Brand、Category，就可以儲存一件單品
- 如果貨品有多個規格（例如校服 T-shirt 有 S／M／L／XL），打開 **「This item has variants」**，填 Option name 同 Values（例如 Size：S, M, L, XL），下面會自動出一行行嘅表格，喺表格直接填每個規格嘅價錢、條碼同 Reorder level，最後撳 **Save** 一次過搞掂
- 表格上面有 **Apply to all**，價錢相同嘅規格可以一次填晒
- 之後想加新規格（例如 XXL），打開呢件貨再加 Values，新嘅規格會標示「New」；已經有庫存紀錄嘅選項唔可以刪除，但可以喺表格停用
- 如果將整件貨停用（Active 關閉），佢所有規格會一齊停用
- **Categories & Brands** 有獨立頁面（右上角 Categories & Brands 按鈕）：分類最多兩層（例如：家用電器 › 智能手機），Brand（例如 IKEA）係獨立欄位，兩者可以自由配搭；New item 時都可以按旁邊嘅 ＋ 即時新增
- 貨品頁可以按名稱／編號／條碼、Brand、Category 篩選；揀上層分類會包括佢下面嘅子分類
- CSV 匯入／匯出（右上角 CSV 掣）多咗 brand 欄，子分類會寫成「上層 > 子分類」；暫時 CSV 未有多規格資料
- 已經有嘅單品唔受影響；單品暫時唔可以改做多規格
- 新增貨品揀規格時，會列出其他貨品用過嘅規格同選項（例如 Size：S、M、L、XL），可以直接揀或者按「Add all」，亦可以輸入新嘅
- Start Here 頁已更新（<http://3.114.114.143/attendance/inventory/workflow>）：中英對照、新增「貨品與規格」說明圖（可下載）、「維護貨品」步驟同 FAQ 常見問題

## 05/11/2026

### 【測試機】Inventory 開始頁改為倉庫步驟

<http://3.114.114.143/attendance/inventory/workflow>

- **Start Here** 先教開倉庫、建品項、登記期初數量
- 進貨要 Confirm 收貨單先加庫存；賣貨開立發票先扣庫存。出貨單只記錄送貨
- Quick Fulfill 可以同時開出貨單和收據，也可以之後再補
- 盤點、調撥、報表的字眼由「分校」改為「倉庫」

## 04/11/2026

### 【測試機】Inventory 倉庫同中心分開

<http://3.114.114.143/attendance/inventory/warehouses>

- 側欄 Inventory → Stock → **Warehouses**：可以新增、修改、停用倉庫
- 倉庫編號會用喺採購單、發票等單號（例如 `PO-MK-000001`）
- 可以揀呢個倉庫屬於邊個中心，也可以留空
- 已經有庫存或者單據嘅倉庫唔可以刪除，系統會提示改為停用
- 升級之後，之前用過嘅中心會自動變成同名倉庫，原有庫存同單據數量不變
- 庫存總覽、採購、銷售等頁面嘅選單改為 **Warehouse 倉庫**；如果未有倉庫，總覽會帶你去倉庫頁先開一個

### 【測試機】Inventory 各頁面統一介面、操作提示同修正

<http://3.114.114.143/attendance/inventory/items>

- **操作提示**：存檔、確認、作廢、收款、匯入 CSV 等成功後，畫面頂部會彈出提示（例如「Item B001G saved」「Receipt SR-… posted · HK$80.00」），唔再喺頁面頂部顯示一條會跟住滾動走嘅橫額
- **出錯提示**：喺彈出視窗入面操作出錯，錯誤會直接顯示喺視窗裏面（唔會再被視窗擋住）；喺頁面上操作出錯會彈出紅色提示
- **加品項提示**：喺採購單、銷售單、收貨單、退貨單加品項時，如果重複揀同一個品項，會自動合併數量並提示「Qty +1 for …」；停用品項會被拒絕並提示
- **彈出視窗**：全部改成分段（Identification / Lines / Payment…）、手機闊度會自動全螢幕、收貨單同退貨單加咗每行小計同總額
- **金額格式**：全部統一顯示成「HK$1,234.50」；日期時間統一用香港時間
- **空白頁面**：冇資料時會顯示圖示同「新增」按鈕；Items 同 Stock 搜尋可以用 barcode
- **今次修正**：
  - 「New Invoice」一打開就出錯、揀銷售單顯示 undefined —— 已修好（由銷售單頁跳過嚟都會預選銷售單）
  - 收款「Paid by」下拉顯示 [object Object] —— 已修好
  - 有整單折扣嘅發票而家可以全數開折讓單；已全數收款嘅發票要先作廢收據先開到折讓單（掣會灰色並提示）
  - 盤點「Apply」改為按差異調整：盤點期間發生嘅出入貨唔會被覆蓋
  - 取消銷售單會連同草稿發票一齊刪除；已取消銷售單嘅發票唔能再開立

### 【測試機】Inventory 商品可以加 Barcode 同其他成本

<http://3.114.114.143/attendance/inventory/items>

- 新增／編輯商品多咗兩格：**Barcode**（條碼，可以掃或者手打，選填）同 **Other cost**（其他成本，選填）
- 之前嗰格「Cost price」改名做 **Purchase price**，意思一樣，入咗嘅資料唔受影響
- Items 表格而家會顯示 **Purchase price** 同 **Other cost** 兩欄（之前嘅「Cost」欄改名做「Purchase price」）
- CSV 滙出／滙入多咗 `barcode` 同 `other_cost` 兩欄；舊格式嘅 CSV 繼續用得

## 29/10/2026

### 【測試機】手機 App 可以用員工編號 + PIN 登入幫人簽到

- 員工而家可以用 **員工編號 + 6 位 PIN**（同報更用嘅係同一個 PIN）登入手機 App
- 登入之後撳 **掃描** 分頁，揀簽到／簽退同地點，就可以掃學生或者其他員工嘅 QR 幫佢哋打卡
- **紀錄** 分頁會見到今日由你掃嘅所有打卡
- 所有員工**預設都有呢個權限**；如果想取消某個員工嘅掃碼權限，Admin 可以去員工資料取消勾選「Can take attendance」
- 員工只能喺自己返開嘅分店掃碼，冇得改或者作廢紀錄（要改請搵 Admin）
- **要裝新版 App 先用得**

### 【測試機】名冊「Join a student」可以直接幫在讀學生加堂／改日期

<http://3.114.114.143/attendance/courses>

- 班次名冊「Join a student」：揀咗已經喺班嘅學生，唔會再顯示「already in the class」鎖住個掣
- **堂費班**：個掣變「Top up sessions」，填加幾多堂（同埋新嘅結束日，如果要延長），撳落去就會加多一筆買堂紀錄，之前嘅紀錄會保留，每筆分開出單
- **月費班**：個掣變「Update」，會自動填返而家嘅開始／結束日同價錢，改完撳落去就更新
- 表格嗰個 **Edit** 照用得；堂費班撳 **Edit** 會見到「Purchase history」，列晒每次買堂嘅日期、堂數、價錢同出咗單未
- 撳表格「Sessions」嗰格（例如「37 sessions ⌄」），下面會展開每次買堂紀錄，再撳一次收埋
- 加堂時開始日唔可以早過學生原本嘅開始日；表單下面會講明結束日會延長定唔變
- 如果同一日已經加過一樣堂數，會再問一次，避免重複撳

## 27/10/2026

### 【正式機】收據列印顯示中心 Logo

<http://57.180.114.85/attendance/receipts>

- 列印 **Official Receipt** 時，左上角會顯示返中心 Logo（之前有時會印咗空白）
- Logo 用中心嘅 **Icon**；未設定 Icon 就用 **Main photo**
- 想更改 Logo：去 **Location Management** → 編輯中心 → **Photos**

### 【正式機】確認視窗加咗提示圖示

- 刪除、作廢等確認視窗，標題左邊會多一個圖示：紅色代表**刪除／作廢等唔可以還原**嘅操作
- 操作方法同之前一樣，冇其他改動

### 【測試機】新功能：Inventory 庫存管理（試用）

<http://3.114.114.143/attendance/inventory/workflow>

測試機側欄新增 **Inventory**，用嚟管理貨品、入貨同銷售。正式機暫時未開放。

- **Start Here**：有成個流程圖，第一次用建議先睇
- **Stock**：建立貨品（**Items**）、睇各中心庫存、盤點（**Stocktakes**）、查異動紀錄（**Movements**）
- **Buying**：開採購單（**Purchase Order**）→ 收貨（**Goods Receipt**）→ 有需要可退貨（**Purchase Return**）
- **Selling**：開銷售單（**Sales Order**，可列印報價單 Proforma）→ 開發票（**Sales Invoice**）→ 送貨（**Delivery Order**）→ 收款（**Sales Receipt**）；退款用 **Sales Credit Note**
- **開發票嗰陣就會扣庫存**，唔係送貨先扣
- **Reports / Dashboard**：銷售、庫存同每月數字
- 庫存低於「Reorder level」、採購單過期、發票逾期未收款，系統會發通知俾管理員
- Inventory 嘅發票、收據、編號同學費完全分開，**唔會影響**學費發票、收據同糧單

### 【測試機】貨品可以上載 3 張相

<http://3.114.114.143/attendance/inventory/items>

- 每件貨品可以上載 **1 張主圖（Main image）+ 2 張副圖（Sub image 1 / 2）**
- 貨品列表只會顯示主圖
- 上載相片後要撳 **Save** 先會儲存；撳 Cancel 唔會保存

---

## 12/10/2026

### 【正式機】導師佣金功能更新

<http://57.180.114.85/attendance/units>

系統現已支援自動計算導師佣金，主要更新如下：

- 可於導師資料嘅 **Compensation** 部分開啟 **Commission / sharing**
- 開啟後預設佣金比例為 **70%**，亦可自行設定 **0%–100%**
- 建立發票時，請選擇正確嘅 **Tutor**
- 佣金會按**已收款發票總額 × 佣金比例**自動計算
- 佣金會計入實際**收款月份**；例如 10 月發票喺 11 月收款，佣金會計入 11 月糧單
- 如有已發出或已付款嘅 **Credit Note**，相關金額會自動扣減
- 計算後嘅佣金會獨立顯示喺糧單嘅 **Commission** 一行，並計入 Gross pay；**Adjustment 1 / 2** 繼續保留作人工調整
- 即使導師當月冇考勤紀錄，只要有合資格嘅已收款發票，系統仍會建立糧單
- 未付款、草稿、已作廢嘅發票，以及已作廢嘅 Receipt，均唔會計算佣金
- 可於糧單 **Details → Commission** 查看已計算發票、Credit Note 同等待付款嘅發票
- 已經 **Approved** 或 **Paid** 嘅糧單唔會被重新計算或覆蓋

#### 使用方法

1. 建立發票時選擇正確嘅 **Tutor**
2. 收款後使用 **Mark Paid** 建立並確認 Receipt
3. 前往 Payroll，Generate 收款日期所屬月份嘅糧單
4. 系統會自動計算佣金並顯示喺 **Commission** 一行

**溫馨提示：**
**Save & Print** 只會儲存及列印發票，唔代表已經收款。必須完成 **Mark Paid／Receipt** 流程後，相關發票先會計算佣金。如 Commission 顯示 `$0.00`，可到 **Details → Commission** 查看係咪仲有發票等待付款。
