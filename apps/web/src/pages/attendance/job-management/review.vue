<script setup lang="ts">
import TimesheetReviewBoard from '@/components/attendance/jobManagement/TimesheetReviewBoard.vue'

definePage({ meta: {} })
</script>

<template>
  <TimesheetReviewBoard
    title="Approvals"
    hint="Approve or query timesheets. The approver is chosen from the engagement when the staff member submits. You do not type a name."
  />
</template>
