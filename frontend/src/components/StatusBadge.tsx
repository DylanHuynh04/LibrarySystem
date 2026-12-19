import React from 'react';

const STATUS_CLASS: Record<string, string> = {
  AVAILABLE: 'badge-ok',
  ACTIVE: 'badge-ok',
  OK: 'badge-ok',
  FULFILLED: 'badge-ok',
  RECEIVED: 'badge-ok',
  RETURNED: 'badge-ok',
  SENT_BACK: 'badge-ok',
  APPROVED: 'badge-held',
  HELD: 'badge-held',
  READY_FOR_PICKUP: 'badge-held',
  READY: 'badge-held',
  RECEIVED_AT_BRANCH: 'badge-held',
  ON_LOAN: 'badge-loan',
  LOANED: 'badge-loan',
  PENDING: 'badge-loan',
  WAITING: 'badge-loan',
  SUBMITTED: 'badge-loan',
  IN_TRANSIT: 'badge-transit',
  PENDING_TRANSFER: 'badge-transit',
  KEPT_AT_RETURN_BRANCH: 'badge-transit',
  LOST: 'badge-danger',
  REJECTED: 'badge-danger',
  EXPIRED: 'badge-danger',
  PAUSED: 'badge-danger',
  CIRCUIT_OPEN: 'badge-danger',
  OVERDUE: 'badge-danger',
  CANCELLED: 'badge-neutral',
};

export const StatusBadge: React.FC<{ status: string; label?: string }> = ({ status, label }) => {
  const cls = STATUS_CLASS[status] || 'badge-neutral';
  return <span className={`badge ${cls}`}>{label || status}</span>;
};
