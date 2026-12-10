<script setup lang="ts">
defineProps<{
  shot: 'master' | 'header' | 'entry' | 'hours' | 'check' | 'submit'
}>()
</script>

<template>
  <svg
    class="shot"
    viewBox="0 0 640 168"
    role="img"
  >
    <rect
      width="640"
      height="168"
      rx="12"
      fill="#f8f7f4"
    />
    <rect
      width="640"
      height="28"
      rx="12"
      fill="#eceae4"
    />
    <rect
      y="16"
      width="640"
      height="12"
      fill="#eceae4"
    />
    <circle
      cx="16"
      cy="14"
      r="4"
      fill="#d0cdc4"
    />
    <circle
      cx="30"
      cy="14"
      r="4"
      fill="#d0cdc4"
    />
    <circle
      cx="44"
      cy="14"
      r="4"
      fill="#d0cdc4"
    />

    <template v-if="shot === 'master'">
      <text
        x="16"
        y="52"
        class="label"
      >Engagement / Activity ID</text>
      <text
        x="210"
        y="52"
        class="label"
      >Company / Activity Name</text>
      <text
        x="470"
        y="52"
        class="label"
      >HKEX Stock Code</text>
      <rect
        x="12"
        y="64"
        width="616"
        height="36"
        rx="8"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <text
        x="20"
        y="86"
        class="value"
      >WY258-AA25</text>
      <text
        x="210"
        y="86"
        class="value"
      >Wuxi Life International</text>
      <text
        x="470"
        y="86"
        class="value"
      >08148.HK</text>
      <text
        x="16"
        y="128"
        class="hint"
      >PIE (Listed) · Engagement Partner Raymond Chan · Manager Kenneth Ho</text>
    </template>

    <template v-else-if="shot === 'header'">
      <text
        x="16"
        y="52"
        class="label"
      >Staff / Partner Name</text>
      <text
        x="176"
        y="52"
        class="label"
      >Staff / Partner ID</text>
      <text
        x="336"
        y="52"
        class="label"
      >Firm Grade</text>
      <text
        x="496"
        y="52"
        class="label"
      >Primary Approver</text>
      <rect
        x="16"
        y="62"
        width="148"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <rect
        x="176"
        y="62"
        width="148"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <rect
        x="336"
        y="62"
        width="148"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <rect
        x="496"
        y="62"
        width="128"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <text
        x="24"
        y="83"
        class="value"
      >May Wong</text>
      <text
        x="184"
        y="83"
        class="value"
      >CCTH-MW</text>
      <text
        x="344"
        y="83"
        class="value"
      >Audit Senior</text>
      <text
        x="504"
        y="83"
        class="value"
      >Kenneth Ho</text>
      <rect
        x="520"
        y="118"
        width="104"
        height="28"
        rx="6"
        fill="#221447"
      />
      <text
        x="548"
        y="137"
        class="on-dark"
      >Save</text>
    </template>

    <template v-else-if="shot === 'entry'">
      <text
        x="16"
        y="52"
        class="label"
      >Work Date</text>
      <text
        x="180"
        y="52"
        class="label"
      >Time Category</text>
      <text
        x="360"
        y="52"
        class="label"
      >Engagement / Activity ID</text>
      <rect
        x="16"
        y="62"
        width="148"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <rect
        x="180"
        y="62"
        width="164"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <rect
        x="360"
        y="62"
        width="264"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <text
        x="24"
        y="83"
        class="value"
      >2026-03-16</text>
      <text
        x="188"
        y="83"
        class="value"
      >Chargeable</text>
      <text
        x="368"
        y="83"
        class="value"
      >WY258-AA25</text>
      <rect
        x="16"
        y="108"
        width="608"
        height="40"
        rx="8"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <text
        x="28"
        y="132"
        class="hint"
      >Wuxi Life · PIE (Listed) · 08148.HK · Annual Audit 2025</text>
    </template>

    <template v-else-if="shot === 'hours'">
      <text
        x="16"
        y="52"
        class="label"
      >Role on Engagement</text>
      <text
        x="220"
        y="52"
        class="label"
      >Audit Phase</text>
      <text
        x="400"
        y="52"
        class="label"
      >Normal</text>
      <text
        x="480"
        y="52"
        class="label"
      >OT</text>
      <text
        x="548"
        y="52"
        class="label"
      >Total</text>
      <rect
        x="16"
        y="62"
        width="188"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <rect
        x="220"
        y="62"
        width="164"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <rect
        x="400"
        y="62"
        width="64"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <rect
        x="476"
        y="62"
        width="56"
        height="32"
        rx="6"
        fill="#fff"
        stroke="#e4e1d8"
      />
      <text
        x="24"
        y="83"
        class="value"
      >Audit Senior</text>
      <text
        x="228"
        y="83"
        class="value"
      >3 Fieldwork</text>
      <text
        x="416"
        y="83"
        class="value"
      >8.0</text>
      <text
        x="492"
        y="83"
        class="value"
      >2.0</text>
      <text
        x="548"
        y="83"
        class="value strong"
      >10.0</text>
      <text
        x="16"
        y="124"
        class="hint"
      >Work Performed / WP Ref</text>
      <text
        x="16"
        y="146"
        class="value"
      >Revenue cut-off testing (WP D01-D04)</text>
    </template>

    <template v-else-if="shot === 'check'">
      <text
        x="16"
        y="56"
        class="label"
      >AFRC Compliance Check</text>
      <rect
        x="16"
        y="70"
        width="72"
        height="26"
        rx="13"
        fill="#e5f6ea"
      />
      <text
        x="34"
        y="88"
        class="pass"
      >PASS</text>
      <rect
        x="16"
        y="112"
        width="420"
        height="32"
        rx="8"
        fill="#fdecec"
      />
      <text
        x="28"
        y="133"
        class="alert"
      >ALERT: Phase 3 after the audit report date</text>
    </template>

    <template v-else>
      <text
        x="16"
        y="56"
        class="label"
      >Week of 2026-03-16</text>
      <rect
        x="16"
        y="70"
        width="132"
        height="32"
        rx="6"
        fill="#221447"
      />
      <text
        x="32"
        y="91"
        class="on-dark"
      >Submit week</text>
      <rect
        x="164"
        y="74"
        width="92"
        height="24"
        rx="12"
        fill="#e8eefc"
      />
      <text
        x="178"
        y="91"
        class="submitted"
      >Submitted</text>
      <text
        x="16"
        y="132"
        class="hint"
      >Approver Kenneth Ho · Approval date fills when he approves</text>
    </template>
  </svg>
</template>

<style scoped>
.shot {
  display: block;
  width: 100%;
  height: auto;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 12px;
  background: #f8f7f4;
}

.label {
  font-size: 11px;
  fill: #8a867c;
  font-family: Inter, sans-serif;
}

.value {
  font-size: 13px;
  fill: #1c1917;
  font-family: Inter, sans-serif;
}

.strong { font-weight: 700; }

.hint {
  font-size: 12px;
  fill: #57534e;
  font-family: Inter, sans-serif;
}

.on-dark {
  font-size: 12px;
  fill: #fff;
  font-family: Inter, sans-serif;
}

.pass {
  font-size: 12px;
  font-weight: 700;
  fill: #157347;
  font-family: Inter, sans-serif;
}

.alert {
  font-size: 12px;
  fill: #b42318;
  font-family: Inter, sans-serif;
}

.submitted {
  font-size: 12px;
  fill: #1d4ed8;
  font-family: Inter, sans-serif;
}
</style>
