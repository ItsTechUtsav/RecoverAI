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
  return request("/api/v1/recovery/decisions");
}


export async function getRecoveryDecision(decisionId) {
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