<script setup lang="ts">
import { STAFF_PORTAL_PATH, STAFF_PORTAL_VIEWS, isStaffPortal } from '@/utils/attendanceSession'

definePage({ meta: {} })

const { ensureAccess } = useAttendanceAdminGate()

const ready = ref(false)
const guideTab = ref('do')

function stepLink(path: string) {
  if (!isStaffPortal())
    return path

  const view = STAFF_PORTAL_VIEWS[path]

  return view ? { path: STAFF_PORTAL_PATH, query: { view } } : null
}

const staffPortal = computed(() => isStaffPortal())

onMounted(async () => {
  ready.value = await ensureAccess({ requireAdmin: false })
})

interface Bi {
  en: string
  zh: string
}

interface DetailLevel {
  who: Bi
  how: Bi
  example: string
  approver: Bi
}

interface Regulation {
  standard: string
  focus: Bi
  control: Bi
  who: Bi
}

interface ExcelStep {
  title: Bi
  detail: Bi
  shot: 'master' | 'header' | 'entry' | 'hours' | 'check' | 'submit'
}

const walk: { icon: string; title: string; to: string; detail: Bi }[] = [
  {
    icon: 'ri-list-settings-line',
    title: 'Reference Lists',
    to: '/attendance/job-management/lists',
    detail: {
      en: 'Check the dropdowns first: firm grade, role, time category, audit phase, work location and non-chargeable codes such as NC-CPD and LV-OTL.',
      zh: '先核對下拉清單：職級、角色、工時類別、審計階段、工作地點，以及 NC-CPD、LV-OTL 這類非收費代號。',
    },
  },
  {
    icon: 'ri-building-line',
    title: 'Client',
    to: '/attendance/clients',
    detail: {
      en: 'Open the client and set Entity Category (AFRC) and HKEX Stock Code. A listed company is PIE (Listed), for example 08148.HK.',
      zh: '打開客戶，填 Entity Category (AFRC) 和 HKEX Stock Code。上市公司選 PIE (Listed)，例如 08148.HK。',
    },
  },
  {
    icon: 'ri-briefcase-4-line',
    title: 'Engagement Master',
    to: '/attendance/job-management/jobs',
    detail: {
      en: 'Add the engagement, for example WY258-AA25. Picking the client fills the category and stock code. Then pick the Engagement Partner, EQR and Engagement Manager.',
      zh: '新增專案，例如 WY258-AA25。選了客戶後，類別和股票代號會自動填上。再選 Engagement Partner、EQR 和 Engagement Manager。',
    },
  },
  {
    icon: 'ri-calendar-check-line',
    title: 'Daily Timesheet',
    to: '/attendance/job-management/my-timesheet',
    detail: {
      en: 'Each person records their own day. Staff can open Daily Timesheet from the staff page after PIN sign-in. One row per engagement. Submit the week when it is complete. You do not choose who approves it.',
      zh: '每人填自己的工時。員工用 PIN 登入員工頁後，可以打開 Daily Timesheet。每個專案一行。填完就提交該週。不用自己選審批人。',
    },
  },
  {
    icon: 'ri-checkbox-multiple-line',
    title: 'Approvals',
    to: '/attendance/job-management/review',
    detail: {
      en: 'Open Approvals with the approver\'s office login. Assistant and senior rows go to the Engagement Manager. Manager rows go to the Engagement Partner. Other rows go to the Primary Approvers, and any one of them can approve. Approve, send it back with a note, or reopen an approved row. HR reviewers then verify approved rows on HR Review.',
      zh: '用審批人的辦公室帳號打開 Approvals。助理和高級的行會到 Engagement Manager。經理的行會到 Engagement Partner。其他行會到 Primary Approver，有多位時任何一位批准即可。可以批准、寫上原因退回，或重開已批准的行。之後由 HR 覆核人在 HR Review 核實。',
    },
  },
  {
    icon: 'ri-bar-chart-box-line',
    title: 'Summary Dashboard',
    to: '/attendance/job-management/dashboard',
    detail: {
      en: 'Use Summary Dashboard for sections A to E of the Excel dashboard: categories, OT and CPD, audit phases, roles and budget. Print / PDF adds the section F declaration and sign-off. All Timesheets is a read-only report with Excel export, for admins, HR, manager grades and approvers.',
      zh: '用 Summary Dashboard 看 Excel 儀表板的 A 至 E 區：類別、加班與 CPD、審計階段、角色及預算。Print / PDF 會加上 F 區聲明及簽署欄。All Timesheets 是唯讀報表，可匯出 Excel，供管理員、HR、經理職級及審批人使用。',
    },
  },
]

const visibleWalk = computed(() => (staffPortal.value ? walk.filter(step => !!STAFF_PORTAL_VIEWS[step.to]) : walk))

const excelSteps: ExcelStep[] = [
  {
    title: { en: 'Step 1: Check Engagement Master', zh: '第 1 步：核對專案主檔' },
    shot: 'master',
    detail: {
      en: 'Confirm the engagement ID exists, for example HY363-AA26, PY231-IR26 or WY258-AA25. Managers and admins add new engagements with budgeted hours, the audit report date and the HKSA 230 archiving deadline.',
      zh: '確認專案編號已存在，例如 HY363-AA26、PY231-IR26 或 WY258-AA25。經理及管理員新增專案時要填預算工時、審計報告日及 HKSA 230 歸檔截止日。',
    },
  },
  {
    title: { en: 'Step 2: Pick the staff on Daily Timesheet', zh: '第 2 步：在工時表揀員工' },
    shot: 'header',
    detail: {
      en: 'On the office page, pick the Staff / Partner Name at the top of Daily Timesheet. On the staff page after PIN sign-in, you only see yourself. The ID, Firm Grade and Primary Approver fill in from Staff Management. Manager grades can pick anyone in their team and fill in for them.',
      zh: '辦公室頁在 Daily Timesheet 頂部揀 Staff / Partner Name。員工用 PIN 登入員工頁後只看到自己。編號、Firm Grade 及 Primary Approver 會從 Staff Management 帶出。經理職級可揀同 Team 的人並代填。',
    },
  },
  {
    title: { en: 'Step 3: Log the day, and repeat the date when the day is split', zh: '第 3 步：記當日工時；同一日拆開就重複日期' },
    shot: 'entry',
    detail: {
      en: 'Enter the work date, then the time category and the engagement or activity. Client, company, PIE or Non-PIE and the engagement type fill in by themselves. Two jobs on one day means two rows with the same date. Do not merge a weekend into a weekday row.',
      zh: '填工作日期，再選工時類別及專案或活動。客戶、公司、PIE 或 Non-PIE 及專案類型會自動帶出。同一日兩個專案就開兩行，日期相同。不要把週末併進平日那一行。',
    },
  },
  {
    title: { en: 'Step 4: Select the role, AFRC phase and hours', zh: '第 4 步：選角色、審計階段及工時' },
    shot: 'hours',
    detail: {
      en: 'For chargeable work, select the role on the engagement, the audit phase (1 to 6) and the work performed with the working paper reference. Normal hours exclude the 1-hour lunch and are up to 8 a day. Overtime is time beyond 8 hours, and weekend or holiday work. Round to 0.1 hour.',
      zh: '收費工作要選專案角色、審計階段（1 至 6）及工作內容連工作底稿編號。正常工時不含 1 小時午膳，每日最多 8 小時。加班是超過 8 小時，以及週末或假期的工作。精確到 0.1 小時。',
    },
  },
  {
    title: { en: 'Step 5: Read the AFRC compliance check', zh: '第 5 步：看合規檢查' },
    shot: 'check',
    detail: {
      en: 'A clear row shows PASS. Fix a red ALERT before you submit, for example a missing phase or role, EQR time after the report date, or fieldwork after the report date.',
      zh: '沒有問題的行顯示 PASS。提交前先處理紅色 ALERT，例如沒有階段或角色、報告日之後的質量覆核，或報告日之後的外勤。',
    },
  },
  {
    title: { en: 'Step 6: Submit every Monday, then the approver reviews', zh: '第 6 步：每星期一提交，再由審批人覆核' },
    shot: 'submit',
    detail: {
      en: 'Submit the week every Monday by 10:00 AM. The approver checks the working paper reference and approves, or sends the row back. An HR reviewer then verifies approved rows, or returns them with a reason. You do not type the approver\'s name on the row.',
      zh: '每星期一上午 10 時前提交該週。審批人核對工作底稿編號後批准，或把該行退回。HR 覆核人其後核實已批准的行，或附原因退回。不用在該行手填審批人姓名。',
    },
  },
]

const statuses: { name: string; meaning: Bi }[] = [
  { name: 'Draft', meaning: { en: 'You can still edit or delete the row.', zh: '仍可修改或刪除。' } },
  { name: 'Submitted', meaning: { en: 'Waiting for your approver. You cannot edit it.', zh: '等待審批，不能修改。' } },
  { name: 'Queried', meaning: { en: 'Sent back with a reason. Fix it and submit again.', zh: '附原因退回。修改後再提交。' } },
  { name: 'Approved', meaning: { en: 'Locked. The approver can reopen it, or HR can return it, with a reason.', zh: '已鎖定。審批人可附原因重開，HR 也可附原因退回。' } },
]

const detailLevels: DetailLevel[] = [
  {
    who: { en: 'Audit Assistant / Audit Senior', zh: '助理／高級' },
    how: {
      en: 'Log daily to 0.1 hour. Record evening and weekend fieldwork or stocktakes as overtime.',
      zh: '每日記錄，精確到 0.1 小時。晚上及週末的外勤或盤點記作加班。',
    },
    example: 'Bank & AR circularisation, revenue substantive testing (WP C01, D01-D05)',
    approver: { en: 'Engagement Manager', zh: '專案經理' },
  },
  {
    who: { en: 'Audit Manager / Senior Manager', zh: '經理／高級經理' },
    how: {
      en: 'Usually 2 to 4 rows a day across the jobs you supervise. Keep planning, fieldwork review, completion review, training and firm work apart.',
      zh: '通常每日 2 至 4 行，按督導的 Job 分開。規劃、外勤覆核、完成覆核、培訓及公司事務要分開記。',
    },
    example: 'Detailed review of revenue recognition and ECL model; coaching senior on clearance notes (WP D01-D08, H03)',
    approver: { en: 'Engagement Partner (EP)', zh: '負責合夥人' },
  },
  {
    who: { en: 'Engagement Partner', zh: '負責合夥人' },
    how: {
      en: 'Log actual time on acceptance, planning and fraud discussions, judgement areas, Audit Committee meetings and report sign-off.',
      zh: '記錄接受委聘、規劃及舞弊討論、重大判斷、審核委員會會議及簽署報告的實際時間。',
    },
    example: 'Chaired HKSA 240/315 planning meeting and approved audit strategy (WP B01-B04)',
    approver: { en: 'Managing Partner / Quality Mgmt Partner (QMP), saved here as Primary Approver', zh: '管理合夥人或質量管理合夥人，在這裡記作 Primary Approver' },
  },
  {
    who: { en: 'Engagement Quality Reviewer', zh: '質量覆核' },
    how: {
      en: 'Log each review session as it happens, before the audit report date. Use the EQR role and phase 5.',
      zh: '每次覆核即時記錄，並須在報告日之前完成。角色選質量覆核，階段選第 5 階段。',
    },
    example: 'Final EQR evaluation of KAMs and going concern before report sign-off (WP EQCR-03)',
    approver: { en: 'Quality Mgmt Partner (QMP), saved here as Primary Approver', zh: '質量管理合夥人，在這裡記作 Primary Approver' },
  },
]

const checks: Bi[] = [
  { en: 'A chargeable row has no job, role, phase or work description.', zh: '收費行沒有 Job、角色、階段或工作內容。' },
  { en: 'The row has no hours.', zh: '該行沒有工時。' },
  { en: 'Work is logged after the audit report date. Only phase 6 (file assembly) is allowed then.', zh: '報告日之後仍記工時。報告日之後只可記第 6 階段（歸檔）。' },
  { en: 'EQR time is logged after the audit report date.', zh: '質量覆核的時間記在報告日之後。' },
  { en: 'Work is logged after the 60-day archiving deadline.', zh: '在 60 日歸檔截止日之後仍記工時。' },
  { en: 'The row is submitted more than 10 days after the work date, or is still not submitted after 10 days.', zh: '工作日之後超過 10 日才提交，或超過 10 日仍未提交。' },
  { en: 'Normal hours for one day add up to more than 8. This is a reminder only.', zh: '同一日的正常工時合計超過 8 小時。這一項只作提示。' },
]

const regulations: Regulation[] = [
  {
    standard: 'HKSQM 1 & HKSA 220 (Revised)\nResource & Time Sufficiency',
    focus: {
      en: 'Whether engagement teams and Partners have sufficient time and competence to perform quality audits without over-boarding.',
      zh: '專案團隊及合夥人是否有足夠時間及能力做好審計，而沒有同時承接過多工作。',
    },
    control: {
      en: 'Tracks ALL actual hours (Normal + Overtime) by Staff Grade, Engagement Role, and PIE vs. Non-PIE status. Removes the legacy 8-hour cap so actual workload and budget overruns are transparently monitored.',
      zh: '記錄所有實際工時（正常＋加班），並按 Staff Grade、Engagement Role 及 PIE vs. Non-PIE 分開。取消舊有 8 小時上限，實際工作量及超出預算會清楚監察。',
    },
    who: { en: 'All Audit Staff, Seniors, Managers & Partners', zh: '全體審計員工、高級、經理及合夥人' },
  },
  {
    standard: 'AFRC Inspection Findings\nAccurate & Contemporaneous Charging',
    focus: {
      en: 'AFRC flags block-booking, under-reporting hours to fit fee budgets (\'ghost hours\'), and late/backdated timesheet entries.',
      zh: 'AFRC 會標出整段預填、為配合收費預算少報工時（ghost hours），以及遲交或補填舊日期的工時。',
    },
    control: {
      en: 'Weekly submission every Monday by 10:00 AM with explicit Monday Submission Date & Approval Date. Flags submissions >10 days after Work Date. Prohibits suppressing overtime hours.',
      zh: '每星期一上午 10 時前提交，並寫明 Monday Submission Date 及 Approval Date。工作日之後超過 10 日才提交會被標出。不可少報加班工時。',
    },
    who: { en: 'All Audit Personnel', zh: '全體審計人員' },
  },
  {
    standard: 'HKSQM 2\nEngagement Quality Review (EQR)',
    focus: {
      en: 'Proving the EQR performed an objective, timely challenge across planning, fieldwork & completion PRIOR to the Audit Report Date.',
      zh: '證明質量覆核在規劃、外勤及完成階段，於報告日之前作出客觀及及時的質疑。',
    },
    control: {
      en: 'Dedicated \'Engagement Quality Reviewer (EQR)\' role and \'5 - EQR Review (HKSQM 2)\' phase. Automated Compliance Check flags any EQR hours logged after the Audit Report Date.',
      zh: '專用角色 Engagement Quality Reviewer (EQR)，階段選 5 - EQR Review (HKSQM 2)。合規檢查會標出報告日之後記錄的質量覆核工時。',
    },
    who: { en: 'EQCR Partners & Technical Reviewers', zh: '質量覆核合夥人及技術覆核人員' },
  },
  {
    standard: 'HKSA 230\nAudit Documentation & 60-Day Assembly',
    focus: {
      en: 'Detecting improper post-report-date audit procedures or backdated working papers after report sign-off or 60-day archiving freeze.',
      zh: '查出報告簽署後，或 60 日歸檔凍結後，仍做報告日之後的審計程序或補填工作底稿。',
    },
    control: {
      en: 'Cross-checks every entry\'s Work Date against the engagement\'s Audit Report Date and 60-Day Archiving Deadline in 5_Engagement_Master. Only Phase 6 (administrative assembly) is permitted post-report date.',
      zh: '每個工作日期都會對上 5_Engagement_Master 裡該專案的報告日及 60 日歸檔截止日。報告日之後只可記第 6 階段（行政歸檔）。',
    },
    who: { en: 'All Engagement Team Members, EP & Manager', zh: '全體專案團隊成員、負責合夥人及經理' },
  },
  {
    standard: 'AFRC Annex D & Practice Review\nPhase & Working Paper Traceability',
    focus: {
      en: 'Reconciling hours charged per Audit Phase (Planning, Execution, Completion, EQR) against actual audit working papers.',
      zh: '核對各審計階段（規劃、執行、完成、質量覆核）所記工時，是否對得上實際工作底稿。',
    },
    control: {
      en: 'Requires selecting the 6-stage AFRC Audit Phase and recording specific Audit Area & Working Paper Ref (e.g., \'Revenue cut-off WP D01-D04\', \'Impairment DCF review WP G02\') instead of generic \'Annual Audit\'.',
      zh: '必須選 6 個 AFRC 審計階段，並寫明審計範圍及工作底稿編號（例如 Revenue cut-off WP D01-D04、Impairment DCF review WP G02），不可只寫 Annual Audit。',
    },
    who: { en: 'All Chargeable Audit Personnel', zh: '全體收費審計人員' },
  },
  {
    standard: 'HKSQM 1 Human Resources\nCPD & OTL Reconciliation',
    focus: {
      en: 'Verifying continuous professional training (CPD) hours and reconciling overtime worked against compensation leave (OTL) taken.',
      zh: '核對持續專業進修（CPD）時數，並把加班與已放的補假（OTL）對數。',
    },
    control: {
      en: 'Standardized non-chargeable codes (NC-CPD, NC-SOQM, LV-OTL, LV-AL, LV-STUDY, LV-EXAM) with automated OTL Earned vs. Taken and CPD tracking on 4_AFRC_Summary_Dashboard.',
      zh: '非收費代號固定為 NC-CPD、NC-SOQM、LV-OTL、LV-AL、LV-STUDY、LV-EXAM。4_AFRC_Summary_Dashboard 自動核對補假賺取與已放，並追蹤 CPD。',
    },
    who: { en: 'All Audit Personnel & HR Dept', zh: '全體審計人員及人事部' },
  },
]
</script>

<template>
  <VContainer
    v-if="ready"
    class="guide-sheet"
  >
    <header class="sheet-head">
      <p class="sheet-kicker">
        Job Management
      </p>
      <h1 class="text-h4 font-weight-medium mb-0">
        Policy Guide
      </h1>
      <p class="text-body-1 text-medium-emphasis mb-2">
        使用說明
      </p>
      <p class="text-body-1 mb-0">
        Record every hour you actually work, both normal and overtime, to 0.1 hour. Submit each week by Monday 10:00 AM.
      </p>
      <p class="text-caption text-medium-emphasis d-block mb-0">
        所有實際工時都要記錄，包括正常工時及加班，精確到 0.1 小時。每星期一上午 10 時前提交。
      </p>
    </header>

    <VTabs
      v-model="guideTab"
      class="guide-tabs"
      color="primary"
      show-arrows
    >
      <VTab value="do">
        What to do
      </VTab>
      <VTab value="rules">
        Regulatory purpose
      </VTab>
      <VTab value="roles">
        How to record
      </VTab>
    </VTabs>
    <VWindow v-model="guideTab">
      <VWindowItem value="do">
        <section aria-labelledby="walk-heading">
          <h2
            id="walk-heading"
            class="section-label"
          >
            What to do <span class="section-zh">怎樣做</span>
          </h2>
          <ol class="walk">
            <li
              v-for="(step, index) in visibleWalk"
              :key="step.title"
            >
              <span
                class="walk-mark"
                aria-hidden="true"
              >
                <VIcon
                  :icon="step.icon"
                  size="20"
                />
              </span>
              <div>
                <p class="step-index mb-1">
                  Step {{ index + 1 }}
                </p>
                <h3 class="text-subtitle-1 font-weight-medium mb-0">
                  {{ step.title }}
                </h3>
                <p class="text-body-2 mt-2 mb-0">
                  {{ step.detail.en }}
                </p>
                <span class="text-caption text-medium-emphasis d-block mb-2">{{ step.detail.zh }}</span>
                <RouterLink
                  v-if="stepLink(step.to)"
                  class="text-primary text-body-2"
                  :to="stepLink(step.to) ?? step.to"
                >
                  Open {{ step.title }}
                </RouterLink>
              </div>
            </li>
          </ol>
        </section>

        <section aria-labelledby="example-heading">
          <h2
            id="example-heading"
            class="section-label"
          >
            One example <span class="section-zh">一個例子</span>
          </h2>
          <VCard
            variant="outlined"
            class="pa-4"
          >
            <h3 class="text-subtitle-1 font-weight-medium mb-1">
              WY258-AA25 · Wuxi Life International Holdings Limited
            </h3>
            <p class="text-body-2 mb-3">
              PIE (Listed), stock code 08148.HK, Engagement Partner Raymond Chan, Engagement Manager Kenneth Ho, audit report date 24 Apr 2026.
            </p>
            <ol class="step-list mb-0">
              <li>
                <span class="text-body-2">On 16 Mar 2026 May Wong (Audit Senior) logs fieldwork at the client site, including overtime.</span>
                <span class="text-caption text-medium-emphasis d-block">2026-03-16，May Wong（Audit Senior）在客戶現場記外勤，包括加班。</span>
              </li>
              <li>
                <span class="text-body-2">She submits that week. The row goes to Kenneth Ho. She does not type his name.</span>
                <span class="text-caption text-medium-emphasis d-block">她提交該週。這一行會到 Kenneth Ho。她不用輸入他的名字。</span>
              </li>
              <li>
                <span class="text-body-2">Kenneth opens Approvals and approves it. His own rows go to Raymond Chan.</span>
                <span class="text-caption text-medium-emphasis d-block">Kenneth 打開 Approvals 並批准。他自己的行會到 Raymond Chan。</span>
              </li>
              <li>
                <span class="text-body-2">On 6 May Jason Leung tries to log Phase 3 after the report date. Approvals shows it as Queried.</span>
                <span class="text-caption text-medium-emphasis d-block">5 月 6 日 Jason Leung 在報告日之後仍填第 3 階段。Approvals 會顯示為 Queried。</span>
              </li>
            </ol>
          </VCard>
        </section>
      </VWindowItem>

      <VWindowItem value="rules">
        <section aria-labelledby="purpose-heading">
          <h2
            id="purpose-heading"
            class="section-label"
          >
            1. Regulatory purpose & AFRC inspection requirements <span class="section-zh">監管目的及 AFRC 檢查要求</span>
          </h2>
          <div class="table-scroll">
            <VTable
              density="comfortable"
              class="jm-data"
            >
              <thead>
                <tr>
                  <th>Regulatory Standard / Area</th>
                  <th>AFRC Inspection Focus</th>
                  <th>Mandatory Firm Timesheet Control Implemented in This Workbook</th>
                  <th>Who Must Comply</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="reg in regulations"
                  :key="reg.standard"
                >
                  <td class="font-weight-medium wrap standard-name">
                    {{ reg.standard }}
                  </td>
                  <td class="wrap">
                    <span class="text-body-2">{{ reg.focus.en }}</span>
                    <span class="text-caption text-medium-emphasis d-block">{{ reg.focus.zh }}</span>
                  </td>
                  <td class="wrap">
                    <span class="text-body-2">{{ reg.control.en }}</span>
                    <span class="text-caption text-medium-emphasis d-block">{{ reg.control.zh }}</span>
                  </td>
                  <td class="wrap">
                    <span class="text-body-2">{{ reg.who.en }}</span>
                    <span class="text-caption text-medium-emphasis d-block">{{ reg.who.zh }}</span>
                  </td>
                </tr>
              </tbody>
            </VTable>
          </div>
        </section>
      </VWindowItem>

      <VWindowItem value="roles">
        <section aria-labelledby="role-heading">
          <h2
            id="role-heading"
            class="section-label"
          >
            2. Role-by-role recording <span class="section-zh">按職級記錄</span>
          </h2>
          <div class="level-grid">
            <VCard
              v-for="level in detailLevels"
              :key="level.who.en"
              variant="outlined"
              class="pa-4"
            >
              <h3 class="text-subtitle-1 font-weight-medium mb-0">
                {{ level.who.en }}
              </h3>
              <span class="text-caption text-medium-emphasis d-block mb-2">{{ level.who.zh }}</span>
              <p class="text-body-2 mb-0">
                {{ level.how.en }}
              </p>
              <span class="text-caption text-medium-emphasis d-block mb-3">{{ level.how.zh }}</span>
              <p class="text-caption mb-3 example">
                e.g. {{ level.example }}
              </p>
              <p class="text-body-2 mb-0">
                Approver: {{ level.approver.en }}
              </p>
              <span class="text-caption text-medium-emphasis d-block">審批人：{{ level.approver.zh }}</span>
            </VCard>
          </div>
        </section>

        <section aria-labelledby="quick-heading">
          <h2
            id="quick-heading"
            class="section-label"
          >
            3. Quick instructions <span class="section-zh">使用步驟</span>
          </h2>
          <ol class="excel-steps">
            <li
              v-for="step in excelSteps"
              :key="step.shot"
            >
              <h3 class="text-subtitle-1 font-weight-medium mb-0">
                {{ step.title.en }}
              </h3>
              <span class="text-caption text-medium-emphasis d-block mb-2">{{ step.title.zh }}</span>
              <p class="text-body-2 mb-0">
                {{ step.detail.en }}
              </p>
              <span class="text-caption text-medium-emphasis d-block mb-3">{{ step.detail.zh }}</span>
              <GuideShot :shot="step.shot" />
            </li>
          </ol>

          <h3 class="text-subtitle-1 font-weight-medium mt-6 mb-2">
            Row status <span class="text-medium-emphasis text-body-2">狀態</span>
          </h3>
          <VTable
            density="comfortable"
            class="jm-data"
          >
            <tbody>
              <tr
                v-for="status in statuses"
                :key="status.name"
              >
                <td class="font-weight-medium status-name">
                  {{ status.name }}
                </td>
                <td>
                  <span class="text-body-2">{{ status.meaning.en }}</span>
                  <span class="text-caption text-medium-emphasis d-block">{{ status.meaning.zh }}</span>
                </td>
              </tr>
            </tbody>
          </VTable>

          <h3 class="text-subtitle-1 font-weight-medium mt-6 mb-2">
            Compliance checks <span class="text-medium-emphasis text-body-2">合規檢查</span>
          </h3>
          <ul class="know-list">
            <li
              v-for="check in checks"
              :key="check.en"
            >
              <span class="text-body-2">{{ check.en }}</span>
              <span class="text-caption text-medium-emphasis d-block">{{ check.zh }}</span>
            </li>
          </ul>
        </section>
      </VWindowItem>
    </VWindow>
  </VContainer>
</template>

<style scoped lang="scss">
@use "@/components/attendance/jobManagement/job-tables.scss";
.guide-sheet {
  max-width: 1080px;
}

.sheet-head {
  padding-bottom: 1.5rem;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.guide-tabs {
  margin-top: 1.25rem;
}

.sheet-kicker {
  margin: 0 0 0.25rem;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgb(var(--v-theme-primary));
}

.section-label {
  margin: 2rem 0 0.75rem;
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}

.section-zh {
  margin-inline-start: 0.5rem;
  letter-spacing: 0.05em;
  text-transform: none;
}

.walk {
  display: grid;
  gap: 0;
  margin: 0;
  padding: 0;
  list-style: none;
}

.walk > li {
  display: grid;
  grid-template-columns: 2.5rem 1fr;
  gap: 0.75rem;
}

.walk > li + li {
  margin-top: 0.25rem;
}

.walk-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 2.5rem;
  height: 2.5rem;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 999px;
  background: rgb(var(--v-theme-surface));
  color: rgb(var(--v-theme-primary));
  position: relative;
  z-index: 1;
}

.walk > li:not(:last-child) .walk-mark::after {
  content: "";
  position: absolute;
  top: 2.5rem;
  bottom: -0.75rem;
  width: 1px;
  background: rgba(var(--v-border-color), var(--v-border-opacity));
}

.setup-rail {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.setup-rail > li {
  padding-top: 0.75rem;
  border-top: 2px solid rgb(var(--v-theme-primary));
}

.step-index {
  font-variant-numeric: tabular-nums;
  font-size: 0.8125rem;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: rgb(var(--v-theme-primary));
}

.step-list,
.know-list {
  margin: 0;
  padding-left: 1.25rem;
}

.step-list li + li,
.know-list li + li {
  margin-top: 0.6rem;
}

.status-name {
  width: 120px;
}

.reg-name {
  width: 220px;
}

.jm-data td.standard-name {
  white-space: pre-line;
}

.level-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}

.excel-steps {
  display: grid;
  gap: 1.75rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.table-scroll {
  overflow-x: auto;
}

.example {
  font-style: italic;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}

@media (max-width: 720px) {
  .setup-rail,
  .level-grid {
    grid-template-columns: 1fr;
  }
}
</style>
