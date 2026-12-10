<script setup lang="ts">
definePage({ meta: {} })

const { ensureAccess } = useAttendanceAdminGate()

const ready = ref(false)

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
}

interface ApproverRule {
  row: Bi
  approver: Bi
}

interface Regulation {
  standard: string
  focus: Bi
}

const setup: { title: Bi; detail: Bi }[] = [
  {
    title: { en: 'Lists', zh: '下拉清單' },
    detail: {
      en: 'An admin keeps the dropdowns: grades, roles, time categories, audit phases, locations and non-chargeable activities.',
      zh: '管理員維護下拉清單：職級、專案角色、工時類別、審計階段、工作地點及非收費活動。',
    },
  },
  {
    title: { en: 'Jobs', zh: '工作' },
    detail: {
      en: 'Each job belongs to one client and one team, e.g. WY258-AA25. The partner, EQR and manager are picked from Staff.',
      zh: '每個 Job 屬於一位 Client 及一個 Team，例如 WY258-AA25。負責合夥人、質量覆核及經理從 Staff 選擇。',
    },
  },
  {
    title: { en: 'Your account', zh: '你的帳號' },
    detail: {
      en: 'An admin links your login to your Staff record. Your audit grade and default approver come from that record.',
      zh: '管理員把你的登入帳號連到你的 Staff 資料。審計職級及預設審批人取自該資料。',
    },
  },
]

const fillSteps: Bi[] = [
  {
    en: 'Add one row per job per day. If you work on two jobs on the same day, add two rows with the same date.',
    zh: '每日每個 Job 一行。同一日做兩個 Job，就開兩行，日期相同。',
  },
  {
    en: 'Pick the time category, then the job or non-chargeable activity. Client, company, PIE status and engagement type fill in by themselves.',
    zh: '選工時類別，再選 Job 或非收費活動。客戶、公司、上市狀態及專案類型會自動帶出。',
  },
  {
    en: 'For chargeable work, pick your role and audit phase, and describe the work with the working paper reference, e.g. "Revenue cut-off testing (WP D01-D04)".',
    zh: '收費工作要選專案角色及審計階段，並寫明工作內容及工作底稿編號，例如「Revenue cut-off testing (WP D01-D04)」。',
  },
  {
    en: 'Enter normal hours (excluding the 1-hour lunch, up to 8 a day) and overtime (beyond 8 hours, weekends and holidays). Round to 0.1 hour.',
    zh: '填正常工時（不含 1 小時午膳，每日最多 8 小時）及加班（超過 8 小時、週末及假期）。精確到 0.1 小時。',
  },
  {
    en: 'Submit your week every Monday by 10:00 AM.',
    zh: '每星期一上午 10 時前提交上一週的工時。',
  },
]

const statuses: { name: string; meaning: Bi }[] = [
  { name: 'Draft', meaning: { en: 'You can still edit or delete the row.', zh: '仍可修改或刪除。' } },
  { name: 'Submitted', meaning: { en: 'Waiting for your approver. You cannot edit it.', zh: '等待審批，不能修改。' } },
  { name: 'Queried', meaning: { en: 'Sent back with a reason. Fix it and submit again.', zh: '附原因退回。修改後再提交。' } },
  { name: 'Approved', meaning: { en: 'Locked. It can no longer be changed.', zh: '已鎖定，不能再修改。' } },
]

const approvers: ApproverRule[] = [
  {
    row: { en: 'Chargeable, role is Audit Assistant or Audit Senior', zh: '收費，角色是助理或高級' },
    approver: { en: 'The job\'s Engagement Manager', zh: '該 Job 的經理' },
  },
  {
    row: { en: 'Chargeable, role is Engagement Manager', zh: '收費，角色是經理' },
    approver: { en: 'The job\'s Engagement Partner', zh: '該 Job 的負責合夥人' },
  },
  {
    row: { en: 'Chargeable, role is Engagement Partner or EQR', zh: '收費，角色是合夥人或質量覆核' },
    approver: { en: 'Your default approver', zh: '你的預設審批人' },
  },
  {
    row: { en: 'Non-chargeable or leave', zh: '非收費或假期' },
    approver: { en: 'Your default approver', zh: '你的預設審批人' },
  },
]

const detailLevels: DetailLevel[] = [
  {
    who: { en: 'Audit Assistant / Audit Senior', zh: '助理／高級' },
    how: {
      en: 'Log daily to 0.1 hour. Record evening and weekend fieldwork or stocktakes as overtime.',
      zh: '每日記錄，精確到 0.1 小時。晚上及週末的外勤或盤點記作加班。',
    },
    example: 'Bank & AR circularisation, revenue substantive testing (WP C01, D01-D05)',
  },
  {
    who: { en: 'Audit Manager / Senior Manager', zh: '經理／高級經理' },
    how: {
      en: 'Usually 2 to 4 rows a day across the jobs you supervise. Keep planning, fieldwork review, completion review, training and firm work apart.',
      zh: '通常每日 2 至 4 行，按督導的 Job 分開。規劃、外勤覆核、完成覆核、培訓及公司事務要分開記。',
    },
    example: 'Detailed review of revenue recognition and ECL model; coaching senior on clearance notes (WP D01-D08, H03)',
  },
  {
    who: { en: 'Engagement Partner', zh: '負責合夥人' },
    how: {
      en: 'Log actual time on acceptance, planning and fraud discussions, judgement areas, Audit Committee meetings and report sign-off.',
      zh: '記錄接受委聘、規劃及舞弊討論、重大判斷、審核委員會會議及簽署報告的實際時間。',
    },
    example: 'Chaired HKSA 240/315 planning meeting and approved audit strategy (WP B01-B04)',
  },
  {
    who: { en: 'Engagement Quality Reviewer', zh: '質量覆核' },
    how: {
      en: 'Log each review session as it happens, before the audit report date. Use the EQR role and phase 5.',
      zh: '每次覆核即時記錄，並須在報告日之前完成。角色選質量覆核，階段選第 5 階段。',
    },
    example: 'Final EQR evaluation of KAMs and going concern before report sign-off (WP EQCR-03)',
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
    standard: 'HKSQM 1 & HKSA 220 (Revised)',
    focus: {
      en: 'Teams and partners have enough time to do quality audits. All actual hours are kept, so overruns can be seen.',
      zh: '團隊及合夥人有足夠時間做好審計。所有實際工時都要記錄，超出預算才看得到。',
    },
  },
  {
    standard: 'AFRC inspection findings',
    focus: {
      en: 'No block-booking, no hiding hours to fit the fee budget, and no late or backdated entries.',
      zh: '不可整段預填，不可為配合收費預算少報工時，也不可遲交或補填舊日期。',
    },
  },
  {
    standard: 'HKSQM 2',
    focus: {
      en: 'The EQR challenge happens across planning, fieldwork and completion, before the report date.',
      zh: '質量覆核在規劃、外勤及完成階段都有進行，而且在報告日之前完成。',
    },
  },
  {
    standard: 'HKSA 230',
    focus: {
      en: 'No audit procedures after the report date, and nothing after the 60-day archiving freeze.',
      zh: '報告日之後不可再做審計程序，60 日歸檔之後不可再改檔案。',
    },
  },
  {
    standard: 'AFRC Annex D',
    focus: {
      en: 'Hours by audit phase can be matched to working papers.',
      zh: '各審計階段的工時可以對上工作底稿。',
    },
  },
  {
    standard: 'HKSQM 1 Human Resources',
    focus: {
      en: 'CPD hours are tracked, and overtime is reconciled with compensation leave taken.',
      zh: '追蹤持續專業進修時數，並核對加班與補假。',
    },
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
        Guide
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

    <section aria-labelledby="setup-heading">
      <h2
        id="setup-heading"
        class="section-label"
      >
        Before you start <span class="section-zh">開始前</span>
      </h2>
      <ol class="setup-rail">
        <li
          v-for="(item, index) in setup"
          :key="item.title.en"
        >
          <span
            class="step-index"
            aria-hidden="true"
          >{{ String(index + 1).padStart(2, '0') }}</span>
          <h3 class="text-subtitle-1 font-weight-medium mt-2 mb-0">
            {{ item.title.en }}
          </h3>
          <span class="text-caption text-medium-emphasis d-block mb-2">{{ item.title.zh }}</span>
          <p class="text-body-2 mb-0">
            {{ item.detail.en }}
          </p>
          <span class="text-caption text-medium-emphasis d-block">{{ item.detail.zh }}</span>
        </li>
      </ol>
    </section>

    <section aria-labelledby="fill-heading">
      <h2
        id="fill-heading"
        class="section-label"
      >
        Fill in your timesheet <span class="section-zh">填寫工時</span>
      </h2>
      <ol class="step-list">
        <li
          v-for="(step, index) in fillSteps"
          :key="index"
        >
          <span class="text-body-2">{{ step.en }}</span>
          <span class="text-caption text-medium-emphasis d-block">{{ step.zh }}</span>
        </li>
      </ol>

      <h3 class="text-subtitle-1 font-weight-medium mt-6 mb-2">
        Row status <span class="text-medium-emphasis text-body-2">狀態</span>
      </h3>
      <VTable density="compact">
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
    </section>

    <section aria-labelledby="approver-heading">
      <h2
        id="approver-heading"
        class="section-label"
      >
        Who approves <span class="section-zh">誰審批</span>
      </h2>
      <p class="text-body-2 mb-0">
        The approver follows from the row. You do not pick one.
      </p>
      <span class="text-caption text-medium-emphasis d-block mb-3">審批人由該行決定，不用自己選擇。</span>
      <VTable density="compact">
        <thead>
          <tr>
            <th>Row 這一行</th>
            <th>Approver 審批人</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="rule in approvers"
            :key="rule.row.en"
          >
            <td>
              <span class="text-body-2">{{ rule.row.en }}</span>
              <span class="text-caption text-medium-emphasis d-block">{{ rule.row.zh }}</span>
            </td>
            <td>
              <span class="text-body-2">{{ rule.approver.en }}</span>
              <span class="text-caption text-medium-emphasis d-block">{{ rule.approver.zh }}</span>
            </td>
          </tr>
        </tbody>
      </VTable>
    </section>

    <section aria-labelledby="detail-heading">
      <h2
        id="detail-heading"
        class="section-label"
      >
        How much detail <span class="section-zh">要寫多細</span>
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
          <p class="text-caption mb-0 example">
            e.g. {{ level.example }}
          </p>
        </VCard>
      </div>
    </section>

    <section aria-labelledby="checks-heading">
      <h2
        id="checks-heading"
        class="section-label"
      >
        Compliance checks <span class="section-zh">合規檢查</span>
      </h2>
      <p class="text-body-2 mb-0">
        The system checks every row and lists all problems it finds. Fix them before you submit.
      </p>
      <span class="text-caption text-medium-emphasis d-block mb-3">系統會檢查每一行，並列出所有問題。提交前請先處理。</span>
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

    <VExpansionPanels class="mt-8">
      <VExpansionPanel title="Why we record time 為何要記錄工時">
        <VExpansionPanelText>
          <VTable density="compact">
            <tbody>
              <tr
                v-for="reg in regulations"
                :key="reg.standard"
              >
                <td class="font-weight-medium reg-name">
                  {{ reg.standard }}
                </td>
                <td>
                  <span class="text-body-2">{{ reg.focus.en }}</span>
                  <span class="text-caption text-medium-emphasis d-block">{{ reg.focus.zh }}</span>
                </td>
              </tr>
            </tbody>
          </VTable>
        </VExpansionPanelText>
      </VExpansionPanel>
    </VExpansionPanels>
  </VContainer>
</template>

<style scoped lang="scss">
.guide-sheet {
  max-width: 880px;
}

.sheet-head {
  padding-bottom: 1.5rem;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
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

.level-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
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
