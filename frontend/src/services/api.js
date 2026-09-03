const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";


async function request(endpoint, options = {}) {
  const response = await fetch(
    `${API_BASE_URL}${endpoint}`,
    {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
    }
  );

  if (!response.ok) {
    let message = `Request failed (${response.status})`;

    try {
      const error = await response.json();

      if (error.detail) {
        message = error.detail;
      }
    } catch {
      // Keep default error message.
    }

    throw new Error(message);
  }

  return response.json();
}


/* =========================================================
   RECOVERY
   ========================================================= */

export async function getRecoveryDecisions() {
  return request(
    "/api/v1/recovery/decisions"
  );
}


export async function getRecoveryDecision(
  decisionId
) {
  return request(
    `/api/v1/recovery/decisions/${decisionId}`
  );
}


/* =========================================================
   TRANSACTIONS
   ========================================================= */

export async function getRecoveryTransactions() {
  return request(
    "/api/v1/recovery/transactions"
  );
}


/*
 * Get complete information for one transaction.
 *
 * Response includes:
 * - customer
 * - transaction
 * - risk
 * - recovery
 * - payment_attempts
 * - audit_events
 */

export async function getRecoveryTransaction(
  transactionId
) {
  return request(
    `/api/v1/recovery/transactions/${transactionId}`
  );
}


/*
 * Alias used by TransactionDetails page.
 *
 * This keeps getRecoveryTransaction available for
 * existing code while also supporting:
 *
 * import { getTransactionDetails } from "../services/api";
 */

export async function getTransactionDetails(
  transactionId
) {
  return getRecoveryTransaction(transactionId);
}


/* =========================================================
   RAZORPAY RECOVERY CHECKOUT
   ========================================================= */

export async function createRecoveryCheckout(
  decisionId
) {
  return request(
    `/api/v1/recovery/decisions/${decisionId}/checkout`,
    {
      method: "POST",
    }
  );
}


/* =========================================================
   DASHBOARD
   ========================================================= */

export async function getDashboardMetrics() {
  return request(
    "/api/v1/recovery/dashboard"
  );
}

export async function runBatchRecovery(
  limit = 100
) {
  return request(
    `/api/v1/recovery/batch/run?limit=${limit}`,
    {
      method: "POST",
    }
  );
}
/* =========================================================
   BATCH RECOVERY
   ========================================================= */

export async function getRecoveryBatches() {
  return request(
    "/api/v1/recovery/batches"
  );
}



export async function getRecoveryBatch(
  batchId
) {
  return request(
    `/api/v1/recovery/batches/${batchId}`
  );
}