import React from 'react';

const STATUS_TONE: Record<string, string> = {
  AVAILABLE: 'st-ok',
  ACTIVE: 'st-ok',
  OK: 'st-ok',
  FULFILLED: 'st-ok',
  RECEIVED: 'st-ok',
  RETURNED: 'st-ok',
  SENT_BACK: 'st-ok',
  APPROVED: 'st-held',
  HELD: 'st-held',
  READY_FOR_PICKUP: 'st-held',
  READY: 'st-held',
  RECEIVED_AT_BRANCH: 'st-held',
  ON_LOAN: 'st-loan',
  LOANED: 'st-loan',
  PENDING: 'st-loan',
  WAITING: 'st-loan',
  SUBMITTED: 'st-loan',
  IN_TRANSIT: 'st-transit',
  PENDING_TRANSFER: 'st-transit',
  KEPT_AT_RETURN_BRANCH: 'st-transit',
  LOST: 'st-danger',
  REJECTED: 'st-danger',
  EXPIRED: 'st-danger',
  PAUSED: 'st-danger',
  CIRCUIT_OPEN: 'st-danger',
  OVERDUE: 'st-danger',
  CANCELLED: 'st-neutral',
};

/** Typographic dot status indicator (eliminates rainbow status-chip soup). */
export const StatusBadge: React.FC<{ status: string; label?: string }> = ({ status, label }) => {
  const tone = STATUS_TONE[status] || 'st-neutral';
  return <span className={`status-dot ${tone}`}>{label || status}</span>;
};
