import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { getRecoveryTransactions } from "../services/api";

import "./Transactions.css";


const FILTERS = {
  ALL: "all",
  FAILED: "failed",
  RECOVERING: "recovering",
  RECOVERED: "recovered",
};


/* =========================================================
   HELPERS
   ========================================================= */

function formatCurrency(amount, currency = "INR") {
  const numericAmount = Number(amount || 0);

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(numericAmount);
}


function formatDate(value) {
  if (!value) {
    return "—";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "—";
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}


function shortId(value, start = 8, end = 6) {
  if (!value) {
    return "—";
  }

  if (value.length <= start + end + 3) {
    return value;
  }

  return `${value.slice(0, start)}...${value.slice(-end)}`;
}


function normalizeStatus(value) {
  return String(value || "").toLowerCase();
}


/* =========================================================
   TRANSACTION STATUS
   ========================================================= */

function getTransactionStatus(item) {
  return normalizeStatus(
    item?.transaction?.status
  );
}


/* =========================================================
   RECOVERY STATUS
   ========================================================= */

function getRecoveryStatus(item) {
  const recovery = item?.recovery;

  if (!recovery) {
    return "none";
  }

  const status = normalizeStatus(
    recovery.status
  );

  if (status === "completed") {
    return "completed";
  }

  if (
    status === "pending" ||
    status === "waiting_for_payment" ||
    status === "processing"
  ) {
    return "recovering";
  }

  if (status === "failed") {
    return "failed";
  }

  return status || "none";
}


/* =========================================================
   FILTER STATUS
   =========================================================
   
   IMPORTANT:
   
   A transaction can have:
   
   Payment Status:
       failed
   
   AND
   
   Recovery Status:
       recovering
   
   at the same time.
   
   For the primary transaction filters we treat the
   actual payment lifecycle as the source of truth.
   
   Therefore:
   
   failed payment -> Failed
   
   captured + completed recovery -> Recovered
   
   active recovery on a non-failed payment -> Recovering
   ========================================================= */

function getFilterStatus(item) {
  const transactionStatus =
    getTransactionStatus(item);

  const recoveryStatus =
    getRecoveryStatus(item);

  /*
   * Successfully recovered transaction.
   */
  if (
    transactionStatus === "captured" &&
    recoveryStatus === "completed"
  ) {
    return FILTERS.RECOVERED;
  }

  /*
   * IMPORTANT:
   *
   * Failed payment remains Failed even when
   * an AI recovery workflow is currently active.
   */
  if (
    transactionStatus === "failed"
  ) {
    return FILTERS.FAILED;
  }

  /*
   * Active recovery for non-failed transactions.
   */
  if (
    recoveryStatus === "recovering" ||
    recoveryStatus === "processing"
  ) {
    return FILTERS.RECOVERING;
  }

  return FILTERS.ALL;
}


/* =========================================================
   RISK
   ========================================================= */

function getRiskClass(level) {
  const normalized = normalizeStatus(level);

  if (normalized === "high") {
    return "high";
  }

  if (normalized === "medium") {
    return "medium";
  }

  if (normalized === "low") {
    return "low";
  }

  return "neutral";
}


/* =========================================================
   DECISION
   ========================================================= */

function getDecisionClass(decision) {
  const normalized =
    normalizeStatus(decision);

  if (normalized.includes("retry")) {
    return "retry";
  }

  if (
    normalized.includes("escalate") ||
    normalized.includes("manual")
  ) {
    return "escalate";
  }

  if (
    normalized.includes("block") ||
    normalized.includes("cancel")
  ) {
    return "danger";
  }

  if (normalized.includes("action")) {
    return "action";
  }

  return "neutral";
}


/* =========================================================
   PAYMENT STATUS LABEL
   ========================================================= */

function getStatusLabel(status) {
  switch (status) {
    case "captured":
      return "Captured";

    case "failed":
      return "Failed";

    case "pending":
      return "Pending";

    case "processing":
      return "Processing";

    default:
      return status
        ? status.charAt(0).toUpperCase() +
            status.slice(1)
        : "Unknown";
  }
}


/* =========================================================
   RECOVERY STATUS LABEL
   ========================================================= */

function getRecoveryLabel(status) {
  switch (status) {
    case "completed":
      return "Recovered";

    case "recovering":
      return "In Recovery";

    case "failed":
      return "Recovery Failed";

    case "none":
      return "—";

    default:
      return status
        ? status
            .split("_")
            .map(
              (part) =>
                part.charAt(0).toUpperCase() +
                part.slice(1)
            )
            .join(" ")
        : "—";
  }
}


/* =========================================================
   PAGE
   ========================================================= */

export default function Transactions() {
  const navigate = useNavigate();

  const [transactions, setTransactions] =
    useState([]);

  const [activeFilter, setActiveFilter] =
    useState(FILTERS.ALL);

  const [loading, setLoading] =
    useState(true);

  const [refreshing, setRefreshing] =
    useState(false);

  const [error, setError] =
    useState("");


  /* =======================================================
     LOAD TRANSACTIONS
     ======================================================= */

  async function loadTransactions(
    showRefresh = false
  ) {
    try {
      setError("");

      if (showRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }

      const response =
        await getRecoveryTransactions();

      /*
       * API normally returns an array.
       *
       * Keep defensive handling for:
       *
       * [
       *   ...
       * ]
       *
       * OR
       *
       * {
       *   data: [...]
       * }
       *
       * OR
       *
       * {
       *   transactions: [...]
       * }
       */

      const data = Array.isArray(response)
        ? response
        : Array.isArray(response?.data)
        ? response.data
        : Array.isArray(
            response?.transactions
          )
        ? response.transactions
        : [];

      setTransactions(data);
    } catch (err) {
      console.error(
        "Failed to load recovery transactions:",
        err
      );

      setError(
        err?.response?.data?.detail ||
          err?.message ||
          "Unable to load transactions."
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }


  /* =======================================================
     INITIAL LOAD
     ======================================================= */

  useEffect(() => {
    loadTransactions();
  }, []);


  /* =======================================================
     COUNTS
     ======================================================= */

  const counts = useMemo(() => {
    const result = {
      all: transactions.length,
      failed: 0,
      recovering: 0,
      recovered: 0,
    };

    transactions.forEach((item) => {
      const transactionStatus =
        getTransactionStatus(item);

      const recoveryStatus =
        getRecoveryStatus(item);

      /*
       * FAILED
       *
       * Count based on the actual payment status.
       *
       * This intentionally does NOT exclude a payment
       * just because its recovery is currently active.
       */
      if (
        transactionStatus === "failed"
      ) {
        result.failed += 1;
      }

      /*
       * RECOVERED
       */
      if (
        transactionStatus === "captured" &&
        recoveryStatus === "completed"
      ) {
        result.recovered += 1;
      }

      /*
       * RECOVERING
       *
       * A transaction with an active recovery workflow.
       *
       * We intentionally keep this as an independent
       * operational metric rather than using getFilterStatus().
       */
      if (
        recoveryStatus === "recovering" ||
        recoveryStatus === "processing"
      ) {
        result.recovering += 1;
      }
    });

    return result;
  }, [transactions]);


  /* =======================================================
     FILTERED TRANSACTIONS
     ======================================================= */

  const filteredTransactions =
    useMemo(() => {
      if (activeFilter === FILTERS.ALL) {
        return transactions;
      }

      return transactions.filter(
        (item) =>
          getFilterStatus(item) ===
          activeFilter
      );
    }, [
      transactions,
      activeFilter,
    ]);


  /* =======================================================
     NAVIGATION
     ======================================================= */

  function openTransaction(
    transactionId
  ) {
    if (!transactionId) {
      return;
    }

    navigate(
      `/transactions/${transactionId}`
    );
  }


  /* =======================================================
     LOADING
     ======================================================= */

  if (loading) {
    return (
      <div className="transactions-page">
        <div className="transactions-loading">
          Loading recovery transactions...
        </div>
      </div>
    );
  }


  /* =======================================================
     RENDER
     ======================================================= */

  return (
    <div className="transactions-page">

      {/* ===================================================
          HEADER
          =================================================== */}

      <div className="page-header">

        <div>
          <p className="eyebrow">
            RECOVERY OPERATIONS
          </p>

          <h1>
            Recovery Transactions
          </h1>

          <p className="page-description">
            Track failed payments, AI recovery
            decisions, and successfully recovered
            revenue in one place.
          </p>
        </div>

        <button
          type="button"
          className="refresh-button"
          onClick={() =>
            loadTransactions(true)
          }
          disabled={refreshing}
        >
          {refreshing
            ? "Refreshing..."
            : "Refresh"}
        </button>

      </div>


      {/* ===================================================
          ERROR
          =================================================== */}

      {error && (
        <div className="error-box">

          <strong>
            Unable to load transactions
          </strong>

          <span>
            {error}
          </span>

        </div>
      )}


      {/* ===================================================
          FILTERS
          =================================================== */}

      <div className="transaction-filters">

        {/* ALL */}

        <button
          type="button"
          className={
            activeFilter === FILTERS.ALL
              ? "filter-button active"
              : "filter-button"
          }
          onClick={() =>
            setActiveFilter(
              FILTERS.ALL
            )
          }
        >
          All

          <span>
            {counts.all}
          </span>
        </button>


        {/* FAILED */}

        <button
          type="button"
          className={
            activeFilter === FILTERS.FAILED
              ? "filter-button active"
              : "filter-button"
          }
          onClick={() =>
            setActiveFilter(
              FILTERS.FAILED
            )
          }
        >
          Failed

          <span>
            {counts.failed}
          </span>
        </button>


        {/* RECOVERING */}

        <button
          type="button"
          className={
            activeFilter ===
            FILTERS.RECOVERING
              ? "filter-button active"
              : "filter-button"
          }
          onClick={() =>
            setActiveFilter(
              FILTERS.RECOVERING
            )
          }
        >
          Recovering

          <span>
            {counts.recovering}
          </span>
        </button>


        {/* RECOVERED */}

        <button
          type="button"
          className={
            activeFilter ===
            FILTERS.RECOVERED
              ? "filter-button active"
              : "filter-button"
          }
          onClick={() =>
            setActiveFilter(
              FILTERS.RECOVERED
            )
          }
        >
          Recovered

          <span>
            {counts.recovered}
          </span>
        </button>

      </div>


      {/* ===================================================
          TABLE / EMPTY STATE
          =================================================== */}

      {filteredTransactions.length === 0 ? (

        <div className="empty-state">

          <div className="empty-icon">
            ✓
          </div>

          <h3>
            No transactions found
          </h3>

          <p>
            There are no transactions matching
            the selected filter.
          </p>

        </div>

      ) : (

        <div className="transactions-card">

          <div className="table-wrapper">

            <table>

              <thead>

                <tr>
                  <th>Transaction</th>
                  <th>Customer</th>
                  <th>Amount</th>
                  <th>Payment Status</th>
                  <th>AI Risk</th>
                  <th>Recovery</th>
                  <th>Decision</th>
                  <th>Updated</th>
                </tr>

              </thead>


              <tbody>

                {filteredTransactions.map(
                  (item) => {

                    const transaction =
                      item?.transaction ||
                      {};

                    const customer =
                      item?.customer ||
                      {};

                    const risk =
                      item?.risk ||
                      {};

                    const recovery =
                      item?.recovery ||
                      {};

                    const transactionStatus =
                      getTransactionStatus(
                        item
                      );

                    const recoveryStatus =
                      getRecoveryStatus(
                        item
                      );

                    const transactionFilter =
                      getFilterStatus(
                        item
                      );

                    const riskLevel =
                      risk.risk_level ||
                      risk.riskLevel;

                    const decision =
                      recovery.decision;


                    return (
                      <tr
                        key={
                          transaction.id ||
                          transaction.external_payment_id
                        }
                        className={
                          `transaction-row ${transactionFilter}`
                        }
                        onClick={() =>
                          openTransaction(
                            transaction.id
                          )
                        }
                      >

                        {/* =================================
                            TRANSACTION
                            ================================= */}

                        <td>

                          <div className="transaction-cell">

                            <strong className="transaction-id">
                              {shortId(
                                transaction.id
                              )}
                            </strong>

                            <span className="payment-id">
                              {shortId(
                                transaction.external_payment_id,
                                12,
                                6
                              )}
                            </span>

                            <span className="method">
                              {transaction.payment_method ||
                                "—"}
                            </span>

                          </div>

                        </td>


                        {/* =================================
                            CUSTOMER
                            ================================= */}

                        <td>

                          <div className="customer-cell">

                            <strong>
                              {customer.name ||
                                "Unknown Customer"}
                            </strong>

                            <span>
                              {customer.email ||
                                "No email"}
                            </span>

                          </div>

                        </td>


                        {/* =================================
                            AMOUNT
                            ================================= */}

                        <td>

                          <span className="amount">
                            {formatCurrency(
                              transaction.amount,
                              transaction.currency
                            )}
                          </span>

                        </td>


                        {/* =================================
                            PAYMENT STATUS
                            ================================= */}

                        <td>

                          <div className="status-cell">

                            <span
                              className={
                                `payment-status-badge ${transactionStatus}`
                              }
                            >

                              <span className="status-dot" />

                              {getStatusLabel(
                                transactionStatus
                              )}

                            </span>


                            {transaction.failure_reason &&
                              transactionStatus ===
                                "failed" && (

                                <span className="failure-reason">

                                  {
                                    transaction.failure_reason
                                  }

                                </span>

                              )}

                          </div>

                        </td>


                        {/* =================================
                            AI RISK
                            ================================= */}

                        <td>

                          <div className="risk-cell">

                            <span
                              className={
                                `risk-badge ${getRiskClass(
                                  riskLevel
                                )}`
                              }
                            >
                              {riskLevel ||
                                "UNKNOWN"}
                            </span>

                            <span className="risk-score">
                              {risk.risk_score != null
                                ? `Score ${Math.round(
                                    Number(
                                      risk.risk_score
                                    )
                                  )}`
                                : "No score"}
                            </span>

                          </div>

                        </td>


                        {/* =================================
                            RECOVERY
                            ================================= */}

                        <td>

                          <div className="recovery-cell">

                            <span
                              className={
                                `recovery-badge ${recoveryStatus}`
                              }
                            >
                              {getRecoveryLabel(
                                recoveryStatus
                              )}
                            </span>


                            {recoveryStatus ===
                              "completed" && (

                              <strong>
                                {formatCurrency(
                                  transaction.amount,
                                  transaction.currency
                                )}
                              </strong>

                            )}

                          </div>

                        </td>


                        {/* =================================
                            DECISION
                            ================================= */}

                        <td>

                          <div className="decision-cell">

                            {decision ? (

                              <span
                                className={
                                  `decision-badge ${getDecisionClass(
                                    decision
                                  )}`
                                }
                              >
                                {String(
                                  decision
                                ).replaceAll(
                                  "_",
                                  " "
                                )}
                              </span>

                            ) : (

                              <span className="decision-badge neutral">
                                —
                              </span>

                            )}


                            {recovery.status && (

                              <span className="decision-status">
                                {String(
                                  recovery.status
                                ).replaceAll(
                                  "_",
                                  " "
                                )}
                              </span>

                            )}

                          </div>

                        </td>


                        {/* =================================
                            UPDATED
                            ================================= */}

                        <td>

                          <span className="updated-date">
                            {formatDate(
                              transaction.updated_at
                            )}
                          </span>

                        </td>

                      </tr>
                    );
                  }
                )}

              </tbody>

            </table>

          </div>


          {/* ===============================================
              FOOTER
              =============================================== */}

          <div className="table-footer">

            Showing{" "}

            <strong>
              {filteredTransactions.length}
            </strong>{" "}

            transaction
            {filteredTransactions.length === 1
              ? ""
              : "s"}

          </div>

        </div>

      )}

    </div>
  );
}