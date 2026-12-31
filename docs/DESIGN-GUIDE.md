# 設計提醒（給之後的自己）

這份是教學和開工前提醒。功能規則、API、部署仍以 [PROJECT-HANDBOOK.md](PROJECT-HANDBOOK.md) 為準。

讀完應能回答四件事：這個專案現在是什麼形狀、下次加功能怎樣做比較穩、怎樣用模組組成完整 ERP、現在值得改什麼。

---

## 1. 先記住結論

這個專案的設計模式可以用。它是管理後台常見的分層：Web／Mobile 打 FastAPI，後端拆成 router、schema、model、service，資料放 PostgreSQL。

現在比較像 **ERP 0.5**：出勤、課程／服務、發票、收條、更表、薪資、工時都有了。主資料名稱、模組邊界、應收閉環還不完整。Inventory 目前在 `aqua-erp-suite` 開發，但那個 repo 是整個專案的複本，不只有 Inventory。哪個 repo 做 ERP 主線要先決定，見 8.5。

之後要做成完整 ERP，做法是 **模組 + 模組 + 模組**。每個模組自己完整，彼此只交換約定好的資料。優先把邊界和主資料做清楚。不必整庫改成 DDD，也不必加 Repository。現在覺得全部混在一起，是因為畫面、路由、資料還掛在同一個 `attendance` 底下，邊界看不出來。

---

## 2. 這個專案現在怎麼分

```text
畫面 / App
  → api/attendance 或 mobile services
  → FastAPI router（路徑、驗證、HTTP 狀態碼）
  → service（掃描、Generate、薪資、發票產生）
  → SQLAlchemy model
  → PostgreSQL
```

| 層 | 放什麼 |
| --- | --- |
| `users` | 能登入後台的帳號 |
| `units` | 會被管理的人或之後的物件。學生和員工都在這裡 |
| `student_profiles` / `staff_profiles` | 只有這種角色才有的資料 |
| `locations` | Team／據點 |
| `attendance_events` | 每一次打卡。錯了就作廢，不改舊列 |
| `attendance_summaries` | 預先算好的日彙總 |
| `payroll_records` | 薪資結果快照，連當時時薪一起凍住 |
| 發票明細 | 出單當下的項目名稱和價錢快照。客戶名稱還沒有快照，見 8.3 |

做得好的地方：

- `User` 和 `Unit` 分開。學生不必有登入帳號。
- Team 範圍集中在 `team_access.py`。沒有指派就回空名單。
- 出勤掃描、防重複、跨日切換放在 service。
- Generate 用 Postgres advisory lock。
- 前端頁面不直接 `fetch`，走 `api/attendance/*` 和 `$attendanceApi`。
- 多品牌、單站功能用 runtime `/api/features`、`/api/branding`。

執行不一致的地方：

- 出勤接近薄路由；學費和 Inventory 的業務大量寫在 router。
- 有的 commit 在 router，有的在 service。
- 很多 Vue 頁和元件同時處理載入、分頁、列印、對話框。
- CPA 的 Client 存在 `unit_type = student`，公司資料放在 `student_profiles`。

---

## 3. DDD 是什麼，這裡要不要用

DDD（Domain-Driven Design，領域驅動設計）要求程式用業務的詞來建模。櫃檯說「這個客戶這個月出 Invoice」，程式裡也應有 Client、Invoice，規則跟現場講法一致。

常見積木：Entity、Value Object、Aggregate、Bounded Context、同一套業務用語。

適合規則很複雜、團隊很大、產品會活很多年的系統。這個專案用其中幾點就夠：

- 業務詞要穩定：Client 不要在資料庫裡永遠叫 student。
- 發票、薪資、出勤事件各自守自己的規則。
- 模組邊界清楚：出勤、帳務、工時、庫存分開。

完整 DDD 的資料夾和 Repository 層，對現在的規模太重。

---

## 4. 下次加功能，照這張清單

開工前先問完再寫程式。

1. **這件事屬於哪個模組？** 見第 8 節。主線未決定前，庫存新功能仍只做在 `aqua-erp-suite`。
2. **畫面用字和資料庫名稱分開了嗎？** 畫面可以叫 Student 或 Client。資料庫用中性名稱，例如 `full_name`。
3. **這是共用資料，還是只有一種角色才有？** 共用放主表。專屬放 profile。
4. **這個值要篩選、唯一、連到別張表嗎？** 要，就開正式欄。不用，或還不確定，可以放有名字的 JSON，例如 `details`。見 5.2。
5. **後端規則放哪？** router 負責 HTTP 和授權。業務規則進 service。不要讓一個 router import 另一個 router 的私有函式。
6. **這次請求誰負責 commit？** 跟同一個模組現有寫法走。新模組先定一種：service 改完資料並 commit，或 router 統一 commit。不要兩種混在同一條新路徑。
7. **前端誰打 API？** 頁面呼叫 `api/attendance` 模組。載入、分頁、錯誤能抽就抽。不要再複製一個上千行的頁面。
8. **舊資料會怎樣？** 發票、薪資、打卡紀錄用快照或作廢。改現價、改名，不應改寫已發出的單。
9. **要不要 migration？** 有改表、約束或索引就要。不要先開 `field1`、`field2`。
10. **文件要改哪裡？** 業務規則改手冊對應章節。這份只在設計原則變了才改。

---

## 5. 資料庫：名稱、預留欄、JSON

### 5.1 欄位跟資料是什麼，不跟畫面叫什麼

| 層 | 例子 |
| --- | --- |
| 資料表 | `units.full_name` |
| 補習社畫面 | Student name |
| CPA 畫面 | Client name |

學生和員工都是「一個人的名字」，所以共用 `full_name`。不要拆成 `student_name`、`staff_name`。

只有這種角色才有的資料，才用專屬名稱：

- 學生／客戶：`school_name`、`guardians`、`entity_category`
- 員工：`employee_id`、`hourly_rate`、`employment_type`

這叫 Class Table Inheritance：共用主表 + 角色子表。以後做 ERP，可再往 Party / Role 走：一個人或一間公司存一次，再掛 customer、employee 這些角色。

### 5.2 現在不要先開無名欄

還不知道以後要存什麼時，不要建：

```text
field1, field2, extra_a, extra_b
```

這種欄過幾個月會沒人記得用途。因為不知道裡面是什麼，也沒辦法決定該用什麼型別、約束或外鍵。

可以用的是有名字的 JSON 欄。這個專案現有的例子：

| 欄位 | 放什麼 | 為什麼適合 JSON |
| --- | --- | --- |
| `locations.details` | Team 的 Extra Details，例如列印用的 `bank_invoice` | 每間公司要填的項目不同，只按 Team 整份讀出 |
| `locations.business_hours` | 每天營業時間，用來計 OT | 結構固定，整份一起讀 |
| `student_profiles.guardians` | 監護人名單 | 人數不固定 |

規則：

- 只是整份讀出來顯示、列印或計算，可以留在 JSON。結構要在程式裡驗證，並寫進手冊。
- 某個 key 要拿來篩選、排序、關聯、做唯一檢查或判斷權限時，開正式欄，寫 migration，把舊資料搬過去。
- 不要為了「以後可能用到」先開空的 JSON 欄。有第一個真實用途才加。
- 需要新欄時，用 Alembic 加。這個專案已經這樣加過 `stock_code`、`staff_unit_id`。

### 5.3 繼續守住的資料規則

- 打卡是事件。彙總和薪資是算出來的結果。
- 錢和歷史單據用快照。
- 能寫進資料庫的規則就寫進去：外鍵、唯一鍵、部分唯一索引。
- 刪除優先用限制或作廢。少直接刪歷史。
- 三台伺服器各有一份資料庫。表裡還沒有 `organization_id`。在決定做 multi-tenant 之前，不要假裝已經有。

---

## 6. 後端和前端，下次怎樣寫

### 後端

新模組跟出勤那條路：

- `deps.py` 做登入和角色。
- `team_access.py` 做 Team 範圍。
- router 薄。
- 規則、查詢組裝、狀態轉換進 `services/`。
- 共用函式放 service 或獨立 helper，不放在另一個 router。

不要再複製 `tuition_invoices.py`、`inventory.py` 那種千行 router。

### 前端

- 頁面和元件不直接 `fetch`。
- 新頁先做成薄殼，流程放元件或 composable。
- 顯示和列印繼續放 `utils/`，並留測試。
- 畫面用字跟品牌 `terms`。不要為了改一個標籤去改資料庫欄位名。

---

## 7. 現在這個專案建議改什麼

下面是建議順序。每一項都要另開工作，先確認再改。這份文件本身不代表已經開工。

### 先做，邊界會比較清楚

1. **決定哪個 repo 是 ERP 主線。** 見 8.5。兩邊正在分岔，拖得越久越難合併。
2. **發票補客戶名稱快照。** 見 8.3。現在客戶改名，已發出的舊單會跟著變。
3. **側欄先按模組分組。** 網址可以暫時仍是 `/attendance/...`。人先看得到 Party、Attendance、Billing、Workforce。
4. **按主線的決定處理 Inventory。** 搬回本 repo，或按手冊 §5 `#M26` 移除。決定之前不要先刪。

### 接著做，比較接近 ERP

5. **應收閉環。** 手冊已記：credit note 尚未沖減原發票、部分收款、帳齡。先把開單、收款、欠款做完整。
6. **把 Client 從 student 分開。** 畫面已經叫 Client。資料仍是 `unit_type = student` 和 `student_profiles`。新功能不要再把客戶專屬欄塞進 student。真要改表，先列會動到的畫面、API、舊資料。
7. **新功能守薄路由，並開始用模組路徑。** 學費若再加大改，把序列化、編號、狀態轉換從 router 抽到 service。新頁不必再預設叫 attendance。
8. **過大的 Vue 頁。** 先拆還在改的頁，例如 Attendance Log、Payroll。不必一次拆完全部舊頁。

### 可以晚一點

9. 統一 commit 入口。
10. `units.status` 把學生狀態和員工狀態拆開。手冊標成可選。
11. 結構化 logging 和 request ID。見 `#M3`。

### 不要做

- 整個專案一次重寫。三台正式機在用，路由名約有 132 行、分布在 26 個檔，權限和 Web 測試也還沒補齊（`#M9`）。
- 一次改完全部網址和資料夾。照 8.4 分步做。
- 完整 DDD、Repository、微服務。

---

## 8. 怎樣用模組組成完整 ERP

完整 ERP 的做法是：一個系統裡放多個模組，每個模組自己完整，彼此只透過約定好的資料和 API 溝通。

```text
Identity  +  Party  +  Org  +  Attendance  +  Catalog  +  Workforce  +  Billing  +  Inventory
誰能登入     客戶員工    Team     出勤          課程服務     更表工時薪資     發票收款      貨倉進出
```

每個模組回答一個問題。模組之間只交換少數共用資料，例如這個客戶的 id、這個 Team 的 id。

生活化例子：一間店可以分成收銀、貨倉、人事。收銀不必知道貨架怎麼盤點，只要知道賣了哪件貨、收了多少錢。三件事加起來，才是整間店在運作。

這叫 **modular monolith（模組化單體）**：還是同一個網站、同一個資料庫，但程式按模組分開。出勤、發票、工時、庫存都可以這樣放在同一個專案裡。

### 8.1 現在為什麼會覺得全部混在一起

混的是邊界看不出來。功能多本身不是問題。

| 現況 | 為什麼會混 |
| --- | --- |
| 網址幾乎都是 `/attendance/...` | Invoices、Payroll、Job Management 都住在 attendance 底下 |
| 側欄是一長條功能 | Job Management 有分組，其他大多平鋪 |
| 後端 `main.py` 一次掛上所有 router | 出勤、學費、工時、庫存同一層 |
| `units` 同時當學生、Client、員工 | CPA 的客戶仍是 `unit_type = student` |
| Payroll 讀出勤彙總，發票讀課程報名 | 模組有依賴，但沒有寫明誰可以讀誰 |
| Inventory 自己有一套 `Customer` | 只用可空的 `student_unit_id` 連到 `units`，沒連的就是另一份客戶資料 |

畫面上看起來就像一個出勤系統後來又塞進很多頁。

### 8.2 每個模組該擁有什麼

一個模組至少有自己的四樣東西：

1. **自己的表**：別的模組不直接改這些表。
2. **自己的 API**：例如之後的 `/api/billing/invoices`。
3. **自己的畫面**：例如之後的 `/billing/invoices`。
4. **自己的規則**：出單、收款、作廢，只在 Billing 裡決定。

| 模組 | 擁有的資料 | 現在大概在哪 |
| --- | --- | --- |
| **Identity** | `users`、登入、Team 指派 | `auth`、`users`、`user_locations` |
| **Party** | 客戶、員工、以後的供應商 | `units`、profiles。現在名字還叫 Unit／Student |
| **Org** | Team／據點 | `locations` |
| **Attendance** | 掃碼、事件、彙總 | `attendance_*`、QR |
| **Catalog** | 課程／服務、報名 | `course_*` |
| **Billing** | 發票、收條、credit note | `tuition_*` |
| **Workforce** | 更表、工時、薪資 | `shifts`、`jobs`、`timesheets`、`payroll` |
| **Inventory** | 貨、倉、進出貨 | `inventory_*`。新功能在 `aqua-erp-suite`，本 repo 留有舊版 |

共用的只有 Identity、Party、Org。其他模組讀客戶 id、員工 id、Team id。不要各自再做一份客戶表。

### 8.3 模組之間怎麼接

下面三條是目標。現有程式還沒完全做到，差距寫在每條後面。

**可以讀別人的資料，不可以直接改別人的表。** Payroll 可以讀員工和出勤彙總，不應直接改 `attendance_events`。

- 現況差距：Generate 學費會直接寫 Catalog 的 `enrollment_purchases.billed_invoice_line_id`，標記這次購買已出單。之後改到這段時，改成呼叫 Catalog 的 service。

**跨模組只傳 id，單據另存當時的內容。** 發票記住 `unit_id`、`location_id`，並把出單當下的名稱和價錢存成快照。

- 現況差距：項目名稱和價錢有快照，客戶名稱沒有。已連結客戶的發票讀現在的 `units.full_name`，客戶改名後舊單也會變。收條有存 `payer_name`，但列表名稱同樣優先讀現在的客戶名。

**一個動作只由一個模組負責。** 「Generate 這個月學費」是 Billing 的事。它可以去問 Catalog 這個學生報了哪些班，但開單、派號、狀態轉換留在 Billing。

依賴方向（箭頭表示「會讀」）：

```text
所有模組              → Identity / Party / Org
Billing              → Catalog
Workforce（Payroll）  → Attendance
Workforce（Payroll）  → Billing（用發票和收條計佣金）
```

反方向不要新增：Attendance 和 Billing 不讀 Payroll，Catalog 不讀 Billing。這樣就不會繞成一團。

- 現況差距：刪除報名時，`course_enrollments.py` 會讀發票，檢查有沒有未作廢的單。這個檢查要保留，之後改成呼叫 Billing 的 service，不直接查發票表。

### 8.4 分三步拆，不必一次搬完

現在全部叫 `attendance`。一次改網址、側欄、權限，風險很大。

1. **先在文件和側欄承認模組。** 側欄改成分組：Party、Attendance、Billing、Workforce。網址可以暫時不動。
2. **新程式按模組放。** 新的 billing API 不再繼續堆進舊的肥 router。新頁面不再預設叫 attendance。舊頁可以慢慢搬。
3. **再改網址和資料夾。** 例如 `/billing/invoices`、`apps/api/app/modules/billing/`。這一步才動路由和權限，要單獨做、單獨測。

### 8.5 待決定：哪個 repo 是 ERP 主線

`aqua-erp-suite` 在 2026-11-12 從本 repo 的 `07f1753` 整份複製出去。它不只有 Inventory，也有自己的 `units`、`users`、出勤、發票和薪資。所以現在是同一套程式分成兩份各自改。

2027-01-01 的情況：

| | `juku-attendance` | `aqua-erp-suite` |
| --- | --- | --- |
| 分開後的 commit | 208 | 16 |
| migration 056、057 | 發票幣種、發票 Job 清單 | Inventory BOM |
| Job Management | 有 | 沒有 |
| 部署 | CPA、CCTH、補習社三台正式機 | 測試機 |

兩邊的 migration 已經撞號，不能直接合併。`aqua-erp-suite` 也改過出勤程式，合併時要逐個 commit 看。

| 選擇 | 好處 | 代價 |
| --- | --- | --- |
| **A. 本 repo 做主線**（建議） | 三台正式機不用換。要搬的主要是那 16 個 commit | Inventory 的 056、057 要改號，測試機要換回本 repo |
| **B. `aqua-erp-suite` 做主線** | 名稱已經是 ERP，畫面已改用 `/erp/...` | 要搬 208 個 commit，三台正式機都要換 |
| **C. 兩個 repo 分開賣** | 兩邊可以各自發展 | 共用的登入、客戶、發票要修兩次，也不會變成一個 full ERP |

只是怕 Inventory 影響正式機的話，不用分 repo。現有的 `INVENTORY_ENABLED` 預設是關，每台機可以自己開關。

決定之前：本 repo 不刪 Inventory，也不加 Inventory 新功能。

### 8.6 什麼時候才拆專案

| 做法 | 適合什麼時候 |
| --- | --- |
| 同一個 repo，裡面分模組 | 現在。一個團隊、三台同類伺服器 |
| 一個模組一個 repo | 團隊或發布節奏真的分開時。拆出去的只能有那個模組，不能整份複製 |
| 每個模組一個獨立資料庫和服務 | 現在太早。登入、客戶、Team 會立刻變成同步問題 |

先做成「一個系統、多個模組」，比拆成很多網站更接近 full ERP。

---

## 9. 開工前再看一次

- 這次是加功能，還是在補邊界？
- 這件事屬於第 8 節哪一個模組？
- 它是在讀別人的主資料，還是在改別人的表？
- 資料庫名稱是中性的，還是把畫面用字寫進了欄位？
- 有沒有開了沒人知道用途的欄？JSON 裡有沒有值其實要篩選或關聯？
- 規則在 service，還是又堆進 router 或超大 Vue 頁？
- 舊發票、舊薪資、舊打卡會不會被這次改動改寫？
- 這件事該做在哪個 repo？主線決定了沒有（8.5）？

有一題答不出來，先停下來問，再寫程式。
