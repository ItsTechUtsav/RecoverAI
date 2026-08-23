import { useEffect, useState } from "react";
import { getRecoveryTransactions } from "../services/api";
import "./Transactions.css";
import { useNavigate } from "react-router-dom";

function formatAmount(amount, currency = "INR") {
  if (amount == null) return "—";

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(amount);
}

function formatProbability(value) {
  if (value == null) return "—";

  return `${Math.round(value * 100)}%`;
}

function formatDecision(decision) {
  if (!decision) return "PENDING";

  return decision
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function formatStatus(status) {
  if (!status) return "—";

  return status
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function getDecisionClass(decision) {
  if (!decision) return "neutral";

  if (decision === "RETRY_PAYMENT") return "retry";
  if (decision === "ESCALATE") return "escalate";
  if (decision === "DO_NOT_RETRY") return "danger";
  if (decision === "STOP_RETRIES") return "danger";
  if (decision === "REQUEST_CUSTOMER_ACTION") {
    return "action";
  }

  return "neutral";
}

function getRiskClass(level) {
  if (!level) return "neutral";

  if (level === "HIGH") return "high";
  if (level === "MEDIUM") return "medium";
  if (level === "LOW") return "low";

  return "neutral";
}

export default function Transactions() {
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const navigate = useNavigate();
  useEffect(() => {
    loadTransactions();
  }, []);

  async function loadTransactions() {
    try {
      setLoading(true);
      setError("");

      const data = await getRecoveryTransactions();

      /*
       * Backend response:
       *
       * [
       *   {
       *     transaction: {...},
       *     risk: {...},
       *     recovery: {...}
       *   }
       * ]
       */

      if (!Array.isArray(data)) {
        throw new Error(
          "Unexpected response received from recovery API."
        );
      }

      setTransactions(data);
    } catch (err) {
      console.error(
        "Failed to load recovery transactions:",
        err
      );

      setError(
        err.message ||
          "Unable to load transactions."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="transactions-page">

      {/* -------------------------------------------------- */}
      {/* Header */}
      {/* -------------------------------------------------- */}

      <section className="page-header">
        <div>
          <p className="eyebrow">
            RECOVERY OPERATIONS
          </p>

          <h1>Failed Transactions</h1>

          <p className="page-description">
            Review failed payments, recovery risk,
            and automated recovery decisions.
          </p>
        </div>

        <button
          className="refresh-button"
          onClick={loadTransactions}
          disabled={loading}
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </section>


      {/* -------------------------------------------------- */}
      {/* Error */}
      {/* -------------------------------------------------- */}

      {error && (
        <div className="error-box">
          <strong>
            Unable to load transactions
          </strong>

          <span>{error}</span>
        </div>
      )}


      {/* -------------------------------------------------- */}
      {/* Loading */}
      {/* -------------------------------------------------- */}

      {loading && !error && (
        <div className="loading-state">
          Loading recovery data...
        </div>
      )}


      {/* -------------------------------------------------- */}
      {/* Empty */}
      {/* -------------------------------------------------- */}

      {!loading &&
        !error &&
        transactions.length === 0 && (
          <div className="empty-state">
            <h3>No failed transactions</h3>

            <p>
              RecoverAI has no failed payments to
              analyse right now.
            </p>
          </div>
        )}


      {/* -------------------------------------------------- */}
      {/* Transactions */}
      {/* -------------------------------------------------- */}

      {!loading &&
        !error &&
        transactions.length > 0 && (
          <section className="transactions-card">

            <div className="table-wrapper">

              <table>

                <thead>
                  <tr>
                    <th>Transaction</th>
                    <th>Amount</th>
                    <th>Failure</th>
                    <th>Risk</th>
                    <th>Recovery</th>
                    <th>Decision</th>
                  </tr>
                </thead>

                <tbody>

                  {transactions.map((item) => {

                    const transaction =
                      item.transaction;

                    const risk =
                      item.risk;

                    const recovery =
                      item.recovery;

                    if (!transaction) {
                      return null;
                    }

                    return (
                      <tr
  key={transaction.id}
  className="transaction-row"
  onClick={() =>
    navigate(
      `/transactions/${transaction.id}`
    )
  }
>

                        {/* -------------------------------- */}
                        {/* Transaction */}
                        {/* -------------------------------- */}

                        <td>
                          <div className="transaction-cell">

                            <span className="transaction-id">
                              {transaction.id
                                ? `${transaction.id.slice(
                                    0,
                                    8
                                  )}...`
                                : "—"}
                            </span>

                            <span className="payment-id">
                              {transaction
                                .external_payment_id ||
                                "—"}
                            </span>

                            <span className="method">
                              {transaction
                                .payment_method ||
                                "Unknown"}
                            </span>

                          </div>
                        </td>


                        {/* -------------------------------- */}
                        {/* Amount */}
                        {/* -------------------------------- */}

                        <td>
                          <span className="amount">
                            {formatAmount(
                              transaction.amount,
                              transaction.currency
                            )}
                          </span>
                        </td>


                        {/* -------------------------------- */}
                        {/* Failure */}
                        {/* -------------------------------- */}

                        <td>
                          <span className="failure-reason">
                            {transaction
                              .failure_reason ||
                              "Unknown failure"}
                          </span>
                        </td>


                        {/* -------------------------------- */}
                        {/* Risk */}
                        {/* -------------------------------- */}

                        <td>
                          <div className="risk-cell">

                            <span
                              className={`risk-badge ${getRiskClass(
                                risk?.risk_level
                              )}`}
                            >
                              {risk?.risk_level ||
                                "UNKNOWN"}
                            </span>

                            {risk?.risk_score !=
                              null && (
                              <span className="risk-score">
                                Score{" "}
                                {risk.risk_score}
                              </span>
                            )}

                          </div>
                        </td>


                        {/* -------------------------------- */}
                        {/* Recovery */}
                        {/* -------------------------------- */}

                        <td>
                          <div className="recovery-cell">

                            <strong>
                              {formatProbability(
                                risk?.recovery_probability
                              )}
                            </strong>

                            <span>
                              probability
                            </span>

                          </div>
                        </td>


                        {/* -------------------------------- */}
                        {/* Decision */}
                        {/* -------------------------------- */}

                        <td>
                          <div className="decision-cell">

                            <span
                              className={`decision-badge ${getDecisionClass(
                                recovery?.decision
                              )}`}
                            >
                              {formatDecision(
                                recovery?.decision
                              )}
                            </span>

                            <span className="decision-status">
                              {formatStatus(
                                recovery?.status
                              )}
                            </span>

                          </div>
                        </td>

                      </tr>
                    );
                  })}

                </tbody>

              </table>

            </div>

          </section>
        )}

    </main>
  );
}