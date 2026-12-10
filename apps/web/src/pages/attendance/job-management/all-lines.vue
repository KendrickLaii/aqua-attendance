<script setup lang="ts">
import TimesheetReviewBoard from '@/components/attendance/jobManagement/TimesheetReviewBoard.vue'

definePage({ meta: { action: 'manage', subject: 'JobAdmin' } })
</script>

<template>
  <TimesheetReviewBoard
    scope="all"
    title="All Timesheets"
    hint="Every submitted timesheet for staff in your teams, including rows that have no approver."
  />
</template>
