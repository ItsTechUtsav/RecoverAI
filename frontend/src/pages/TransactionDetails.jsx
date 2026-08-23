import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import {
  getRecoveryTransactions,
  createRecoveryCheckout,
} from "../services/api";

import "./TransactionDetails.css";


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


function formatDate(value) {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}


function formatLabel(value) {
  if (!value) return "—";

  return value
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/\b\w/g, (char) => char.toUpperCase());
}


function getRiskClass(level) {
  if (level === "HIGH") return "high";
  if (level === "MEDIUM") return "medium";
  if (level === "LOW") return "low";

  return "neutral";
}


function getDecisionClass(decision) {
  if (decision === "RETRY_PAYMENT") {
    return "retry";
  }

  if (
    decision === "DO_NOT_RETRY" ||
    decision === "STOP_RETRIES"
  ) {
    return "danger";
  }

  if (decision === "ESCALATE") {
    return "escalate";
  }

  if (decision === "REQUEST_CUSTOMER_ACTION") {
    return "action";
  }

  return "neutral";
}


function getStatusClass(status) {
  if (status === "completed") return "completed";

  if (status === "failed") return "failed";

  if (status === "waiting_for_payment") {
    return "waiting";
  }

  return "neutral";
}


export default function TransactionDetails() {

  const { transactionId } = useParams();

  const navigate = useNavigate();


  // -------------------------------------------------------
  // Transaction data
  // -------------------------------------------------------

  const [data, setData] = useState(null);

  const [loading, setLoading] =
    useState(true);

  const [error, setError] =
    useState("");


  // -------------------------------------------------------
  // Checkout state
  // -------------------------------------------------------

  const [checkoutLoading, setCheckoutLoading] =
    useState(false);

  const [checkoutError, setCheckoutError] =
    useState("");

  const [checkout, setCheckout] =
    useState(null);


  // -------------------------------------------------------
  // Load transaction
  // -------------------------------------------------------
  useEffect(() => {
  loadTransaction();
  }, [transactionId]);

  async function loadTransaction() {
  try {
    setLoading(true);
    setError("");

    const response = await getRecoveryTransactions();

    const transactions = Array.isArray(response)
      ? response
      : response.transaction || [];

    const match = transactions.find(
      (item) =>
        item.transaction?.id === transactionId
    );
    if (!match) {
      throw new Error(
        "Transaction could not be found."
      );
    }

    setData(match);
  } catch (err) {
    console.error(
      "Failed to load transaction:",
      err
    );

    setError(
      err.message ||
        "Unable to load transaction."
    );
  } finally {
    setLoading(false);
  }
}


  // -------------------------------------------------------
  // Create Razorpay recovery checkout
  // -------------------------------------------------------

  async function handleCreateCheckout() {
  if (!data?.recovery?.id) {
    setCheckoutError(
      "Recovery decision ID is not available."
    );
    return;
  }

  try {
    setCheckoutLoading(true);
    setCheckoutError("");
    setCheckout(null);

    const result =
      await createRecoveryCheckout(
        data.recovery.id
      );

    console.log(
      "CHECKOUT RESPONSE:",
      result
    );

    setCheckout(result);

    if (!window.Razorpay) {
      throw new Error(
        "Razorpay Checkout failed to load."
      );
    }

    const options = {
      key: result.key_id,

      amount: result.amount,

      currency: result.currency,

      name: "RecoverAI",

      description:
        "Payment Recovery",

      order_id: result.order_id,

      handler: function (response) {
        console.log(
          "RAZORPAY PAYMENT RESPONSE:",
          response
        );

        setCheckout({
          ...result,
          payment_id:
            response.razorpay_payment_id,
          payment_order_id:
            response.razorpay_order_id,
          signature:
            response.razorpay_signature,
        });
      },

      modal: {
        ondismiss: function () {
          console.log(
            "Razorpay Checkout closed."
          );
        },
      },

      theme: {
        color: "#d99a22",
      },
    };

    const razorpay =
      new window.Razorpay(options);

    razorpay.on(
      "payment.failed",
      function (response) {
        console.error(
          "RAZORPAY PAYMENT FAILED:",
          response.error
        );

        setCheckoutError(
          response.error?.description ||
            "Payment failed."
        );
      }
    );

    razorpay.open();

  } catch (err) {
    console.error(
      "Failed to create recovery checkout:",
      err
    );

    setCheckoutError(
      err.message ||
        "Unable to create recovery checkout."
    );

  } finally {
    setCheckoutLoading(false);
  }
}


  // -------------------------------------------------------
  // Loading state
  // -------------------------------------------------------

  if (loading) {

    return (
      <main className="transaction-details-page">

        <div className="details-loading">
          Loading transaction details...
        </div>

      </main>
    );
  }


  // -------------------------------------------------------
  // Error state
  // -------------------------------------------------------

  if (error) {

    return (
      <main className="transaction-details-page">

        <button
          className="back-button"
          onClick={() =>
            navigate("/transactions")
          }
        >
          ← Back to Transactions
        </button>


        <div className="details-error">

          <h2>
            Unable to load transaction
          </h2>

          <p>
            {error}
          </p>

        </div>

      </main>
    );
  }


  // -------------------------------------------------------
  // Data
  // -------------------------------------------------------

  const transaction = data.transaction;

  const risk = data.risk;

  const recovery = data.recovery;


  return (
    <main className="transaction-details-page">


      {/* ================================================= */}
      {/* HEADER */}
      {/* ================================================= */}

      <section className="details-header">

        <div>

          <button
            className="back-button"
            onClick={() =>
              navigate("/transactions")
            }
          >
            ← Back to Transactions
          </button>


          <p className="eyebrow">
            TRANSACTION DETAILS
          </p>


          <h1>
            {formatAmount(
              transaction.amount,
              transaction.currency
            )}
          </h1>


          <p className="details-subtitle">

            {transaction.external_payment_id}

            <span className="dot">
              •
            </span>

            {transaction.payment_method ||
              "Payment method unavailable"}

          </p>

        </div>


        <div className="transaction-status">

          <span className="status-label">
            Payment Status
          </span>

          <span className="payment-status">
            {formatLabel(
              transaction.status
            )}
          </span>

        </div>

      </section>


      {/* ================================================= */}
      {/* MAIN GRID */}
      {/* ================================================= */}

      <section className="details-grid">


        {/* ================================================= */}
        {/* PAYMENT INFORMATION */}
        {/* ================================================= */}

        <article className="details-card">

          <div className="card-heading">

            <div>

              <p className="card-eyebrow">
                PAYMENT
              </p>

              <h2>
                Transaction
              </h2>

            </div>

          </div>


          <div className="info-list">

            <div className="info-row">

              <span>
                Transaction ID
              </span>

              <strong className="mono">
                {transaction.id}
              </strong>

            </div>


            <div className="info-row">

              <span>
                Payment ID
              </span>

              <strong className="mono">
                {transaction.external_payment_id}
              </strong>

            </div>


            <div className="info-row">

              <span>
                Amount
              </span>

              <strong>
                {formatAmount(
                  transaction.amount,
                  transaction.currency
                )}
              </strong>

            </div>


            <div className="info-row">

              <span>
                Currency
              </span>

              <strong>
                {transaction.currency}
              </strong>

            </div>


            <div className="info-row">

              <span>
                Payment Method
              </span>

              <strong>
                {transaction.payment_method ||
                  "Unavailable"}
              </strong>

            </div>


            <div className="info-row">

              <span>
                Created
              </span>

              <strong>
                {formatDate(
                  transaction.created_at
                )}
              </strong>

            </div>

          </div>

        </article>


        {/* ================================================= */}
        {/* FAILURE */}
        {/* ================================================= */}

        <article className="details-card">

          <div className="card-heading">

            <div>

              <p className="card-eyebrow">
                FAILURE
              </p>

              <h2>
                Payment Failure
              </h2>

            </div>

          </div>


          <div className="failure-panel">

            <span className="failure-title">
              Failure reason
            </span>

            <p>
              {transaction.failure_reason ||
                "No failure reason recorded."}
            </p>

          </div>


          {risk && (

            <div className="classification">

              <span>
                Classification
              </span>

              <strong>
                {formatLabel(
                  risk.failure_classification
                )}
              </strong>

            </div>

          )}

        </article>


        {/* ================================================= */}
        {/* AI RISK */}
        {/* ================================================= */}

        <article className="details-card risk-card">

          <div className="card-heading">

            <div>

              <p className="card-eyebrow">
                AI ASSESSMENT
              </p>

              <h2>
                Recovery Risk
              </h2>

            </div>


            {risk && (

              <span
                className={`risk-badge ${getRiskClass(
                  risk.risk_level
                )}`}
              >
                {risk.risk_level}
              </span>

            )}

          </div>


          {risk ? (

            <>

              <div className="risk-metrics">


                <div className="metric">

                  <span>
                    Risk Score
                  </span>

                  <strong>
                    {risk.risk_score}
                  </strong>

                  <small>
                    out of 100
                  </small>

                </div>


                <div className="metric">

                  <span>
                    Recovery Probability
                  </span>

                  <strong>
                    {formatProbability(
                      risk.recovery_probability
                    )}
                  </strong>

                  <small>
                    estimated
                  </small>

                </div>


                <div className="metric">

                  <span>
                    Expected Recovery
                  </span>

                  <strong>
                    {formatAmount(
                      risk.expected_recovery,
                      transaction.currency
                    )}
                  </strong>

                  <small>
                    estimated value
                  </small>

                </div>


              </div>


              <div className="reasoning">

                <span>
                  Model reasoning
                </span>

                <p>
                  {risk.reasoning ||
                    "No reasoning available."}
                </p>

              </div>


              <div className="model-info">

                <span>
                  Model
                </span>

                <strong>
                  {risk.model_version ||
                    "Unknown"}
                </strong>

              </div>

            </>

          ) : (

            <div className="no-data">

              No risk assessment is available
              for this transaction.

            </div>

          )}

        </article>


        {/* ================================================= */}
        {/* RECOVERY DECISION */}
        {/* ================================================= */}

        <article className="details-card">

          <div className="card-heading">

            <div>

              <p className="card-eyebrow">
                AUTOMATED RECOVERY
              </p>

              <h2>
                Recovery Decision
              </h2>

            </div>


            {recovery && (

              <span
                className={`decision-badge ${getDecisionClass(
                  recovery.decision
                )}`}
              >
                {formatLabel(
                  recovery.decision
                )}
              </span>

            )}

          </div>


          {recovery ? (

            <>

              <div className="info-list">


                <div className="info-row">

                  <span>
                    Decision
                  </span>

                  <strong>
                    {formatLabel(
                      recovery.decision
                    )}
                  </strong>

                </div>


                <div className="info-row">

                  <span>
                    Priority
                  </span>

                  <strong>
                    {recovery.priority}
                  </strong>

                </div>


                <div className="info-row">

                  <span>
                    Status
                  </span>

                  <strong
                    className={`recovery-status ${getStatusClass(
                      recovery.status
                    )}`}
                  >
                    {formatLabel(
                      recovery.status
                    )}
                  </strong>

                </div>


                <div className="info-row">

                  <span>
                    Execution Attempts
                  </span>

                  <strong>
                    {recovery.execution_attempts}
                  </strong>

                </div>


                <div className="info-row">

                  <span>
                    Policy
                  </span>

                  <strong>
                    {recovery.policy_version ||
                      "—"}
                  </strong>

                </div>


                <div className="info-row">

                  <span>
                    Scheduled At
                  </span>

                  <strong>
                    {formatDate(
                      recovery.scheduled_at
                    )}
                  </strong>

                </div>


                <div className="info-row">

                  <span>
                    Executed At
                  </span>

                  <strong>
                    {formatDate(
                      recovery.executed_at
                    )}
                  </strong>

                </div>


              </div>


              {/* ========================================= */}
              {/* CHECKOUT ACTION */}
              {/* ========================================= */}

              {recovery.decision ===
                "RETRY_PAYMENT" &&
                recovery.status ===
                  "waiting_for_payment" && (

                <div className="checkout-action">

                  <div>

                    <strong>
                      Recovery payment is ready
                    </strong>

                    <span>
                      Create a secure Razorpay
                      recovery checkout for this
                      transaction.
                    </span>

                  </div>


                  <button
                    className="checkout-button"
                    onClick={
                      handleCreateCheckout
                    }
                    disabled={
                      checkoutLoading
                    }
                  >

                    {checkoutLoading
                      ? "Creating..."
                      : "Create Recovery Checkout"}

                  </button>

                </div>

              )}


              {/* ========================================= */}
              {/* CHECKOUT ERROR */}
              {/* ========================================= */}

              {checkoutError && (

                <div className="checkout-error">

                  {checkoutError}

                </div>

              )}


              {/* ========================================= */}
              {/* CHECKOUT RESULT */}
              {/* ========================================= */}

              {checkout && (

                <div className="checkout-result">

                  <span>
                    Checkout Created
                  </span>

                  <strong>
                    {checkout.order_id ||
                      checkout.id ||
                      "Recovery checkout ready"}
                  </strong>

                </div>

              )}

            </>

          ) : (

            <div className="no-data">

              No recovery decision has been
              created for this transaction.

            </div>

          )}

        </article>


        {/* ================================================= */}
        {/* DECISION REASON */}
        {/* ================================================= */}

        {recovery && (

          <article className="details-card full-width">

            <div className="card-heading">

              <div>

                <p className="card-eyebrow">
                  POLICY EXPLANATION
                </p>

                <h2>
                  Why RecoverAI Chose This Action
                </h2>

              </div>

            </div>


            <div className="decision-reason">

              <p>
                {recovery.reason ||
                  "No decision reasoning recorded."}
              </p>

            </div>


            {recovery.last_error && (

              <div className="execution-error">

                <span>
                  Last execution error
                </span>

                <p>
                  {recovery.last_error}
                </p>

              </div>

            )}

          </article>

        )}

      </section>

    </main>
  );
}