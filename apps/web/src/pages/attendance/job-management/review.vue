<script setup lang="ts">
import TimesheetReviewBoard from '@/components/attendance/jobManagement/TimesheetReviewBoard.vue'

definePage({ meta: {} })
</script>

<template>
  <TimesheetReviewBoard
    title="Approvals"
    hint="Approve or query timesheets. Approvers are chosen automatically when the staff member submits. When a line has several approvers, any one of them can approve it."
  />
</template>
