export default [
  {
    title: 'Dashboard',
    icon: { icon: 'ri-dashboard-line' },
    to: 'attendance-dashboard',
  },
  {
    title: 'Unit Management',
    icon: { icon: 'ri-group-line' },
    to: 'attendance-units',
  },
  {
    title: 'Student Management',
    icon: { icon: 'ri-user-line' },
    to: 'attendance-clients',
  },
  {
    title: 'Staff Management',
    icon: { icon: 'ri-briefcase-line' },
    to: 'attendance-staff',
    action: 'manage',
    subject: 'StaffAdmin',
  },
  {
    title: 'QR Codes',
    icon: { icon: 'ri-qr-code-line' },
    to: 'attendance-qr-codes',
  },
  {
    title: 'Attendance Log',
    icon: { icon: 'ri-list-check' },
    to: 'attendance-log',
  },
  {
    title: 'Summaries',
    icon: { icon: 'ri-calendar-todo-line' },
    to: 'attendance-summaries',
  },
  {
    title: 'Shifts',
    icon: { icon: 'ri-calendar-schedule-line' },
    to: 'attendance-shifts',
    action: 'manage',
    subject: 'Shift',
  },
  {
    title: 'Payroll',
    icon: { icon: 'ri-money-cny-circle-line' },
    to: 'attendance-payroll',
    action: 'manage',
    subject: 'Payroll',
  },
  {
    title: 'Courses',
    icon: { icon: 'ri-book-open-line' },
    to: 'attendance-courses',
  },
  {
    title: 'Inventory',
    icon: { icon: 'ri-archive-line' },
    children: [
      { title: 'Start Here', to: 'attendance-inventory-workflow', icon: { icon: 'ri-compass-3-line' } },
      { title: 'Dashboard', to: 'attendance-inventory-dashboard' },
      {
        title: 'Stock',
        icon: { icon: 'ri-stack-line' },
        children: [
          { title: 'Stock Overview', to: 'attendance-inventory' },
          { title: 'Items', to: 'attendance-inventory-items' },
          { title: 'Categories & Brands', to: 'attendance-inventory-categories' },
          { title: 'Warehouses', to: 'attendance-inventory-warehouses' },
          { title: 'Stocktakes', to: 'attendance-inventory-stocktakes' },
          { title: 'Movements', to: 'attendance-inventory-movements' },
        ],
      },
      {
        title: 'Buying',
        icon: { icon: 'ri-shopping-cart-line' },
        children: [
          { title: 'Purchase Orders', to: 'attendance-inventory-purchase-orders' },
          { title: 'Goods Receipts', to: 'attendance-inventory-goods-receipts' },
          { title: 'Purchase Returns', to: 'attendance-inventory-purchase-returns' },
          { title: 'Suppliers', to: 'attendance-inventory-suppliers' },
        ],
      },
      {
        title: 'Selling',
        icon: { icon: 'ri-store-2-line' },
        children: [
          { title: 'Sales Orders', to: 'attendance-inventory-sales-orders' },
          { title: 'Delivery Orders', to: 'attendance-inventory-delivery-orders' },
          { title: 'Sales Invoices', to: 'attendance-inventory-invoices' },
          { title: 'Sales Receipts', to: 'attendance-inventory-receipts' },
          { title: 'Sales Credit Notes', to: 'attendance-inventory-credit-notes' },
          { title: 'Customers', to: 'attendance-inventory-customers' },
        ],
      },
      { title: 'Reports', to: 'attendance-inventory-reports' },
    ],
  },
  {
    title: 'Job Management',
    icon: { icon: 'ri-timer-line' },
    children: [
      { title: 'Guide', to: 'attendance-job-management-guide', icon: { icon: 'ri-compass-3-line' } },
      { title: 'Jobs', to: 'attendance-job-management-jobs', icon: { icon: 'ri-briefcase-4-line' } },
      { title: 'Lists', to: 'attendance-job-management-lists', icon: { icon: 'ri-list-settings-line' }, action: 'manage', subject: 'JobAdmin' },
    ],
  },
  {
    title: 'Invoices',
    icon: { icon: 'ri-bill-line' },
    to: 'attendance-invoices',
  },
  {
    title: 'Credit Notes',
    icon: { icon: 'ri-refund-2-line' },
    to: 'attendance-credit-notes',
  },
  {
    title: 'Receipts',
    icon: { icon: 'ri-receipt-line' },
    to: 'attendance-receipts',
  },
  {
    title: 'Notifications',
    icon: { icon: 'ri-notification-3-line' },
    to: 'attendance-notifications',
  },
  {
    title: 'Audit Logs',
    icon: { icon: 'ri-shield-keyhole-line' },
    to: 'attendance-audit-logs',
    action: 'manage',
    subject: 'AuditLog',
  },
  {
    title: 'Location Management',
    icon: { icon: 'ri-map-pin-line' },
    to: 'attendance-locations',
  },
  {
    title: 'User Management',
    icon: { icon: 'ri-admin-line' },
    to: 'attendance-users',
    action: 'manage',
    subject: 'User',
  },
]
