import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import {
  createRecoveryCheckout,
  getTransactionDetails,
} from "../services/api";

import "./TransactionDetails.css";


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


function normalize(value) {
  return String(value || "").toLowerCase();
}


function pretty(value) {
  if (!value) {
    return "—";
  }

  return String(value)
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) =>
      letter.toUpperCase()
    );
}


function getRiskClass(level) {
  const value = normalize(level);

  if (value === "high") {
    return "high";
  }

  if (value === "medium") {
    return "medium";
  }

  if (value === "low") {
    return "low";
  }

  return "neutral";
}


function getDecisionClass(decision) {
  const value = normalize(decision);

  if (value.includes("retry")) {
    return "retry";
  }

  if (value.includes("escalate")) {
    return "escalate";
  }

  if (
    value.includes("stop") ||
    value.includes("do_not_retry") ||
    value.includes("customer_action") ||
    value.includes("block") ||
    value.includes("cancel")
  ) {
    return "danger";
  }

  return "neutral";
}


function getAttemptClass(status) {
  const value = normalize(status);

  if (value === "captured") {
    return "captured";
  }

  if (value === "failed") {
    return "failed";
  }

  if (value === "superseded") {
    return "failed";
  }

  return "pending";
}


/* =========================================================
   PAYMENT ATTEMPT HELPERS
   ========================================================= */

/*
 * FINAL ATTEMPT LIFECYCLE
 *
 * Actual payment attempts:
 *
 *   failed
 *   captured
 *
 * These DO NOT count:
 *
 *   checkout_created
 *   superseded
 */

function isActualPaymentAttempt(attempt) {
  const status = normalize(attempt?.status);

  return (
    status === "failed" ||
    status === "captured"
  );
}


function isCheckoutCreated(attempt) {
  return (
    normalize(attempt?.status) ===
    "checkout_created"
  );
}


function isSuperseded(attempt) {
  return (
    normalize(attempt?.status) ===
    "superseded"
  );
}


function getActualPaymentAttempts(attempts) {
  return attempts.filter(
    isActualPaymentAttempt
  );
}


function getCheckoutEvents(attempts) {
  return attempts.filter(
    isCheckoutCreated
  );
}


function getNextPaymentAttemptNumber(
  attempts
) {
  const actualAttempts =
    getActualPaymentAttempts(attempts);

  if (actualAttempts.length === 0) {
    return 1;
  }

  return (
    Math.max(
      ...actualAttempts.map(
        (attempt) =>
          Number(
            attempt.attempt_number || 0
          )
      )
    ) + 1
  );
}


/* =========================================================
   RECOVERY STATE
   ========================================================= */

function isRecovered(data) {
  return (
    normalize(
      data?.transaction?.status
    ) === "captured" &&
    normalize(
      data?.recovery?.status
    ) === "completed"
  );
}


function isRetryDecision(decision) {
  return (
    normalize(decision) ===
    "retry_payment"
  );
}


function isCustomerActionDecision(
  decision
) {
  return (
    normalize(decision) ===
    "request_customer_action"
  );
}


function isEscalatedDecision(decision) {
  return (
    normalize(decision) ===
    "escalate"
  );
}


function isStoppedDecision(decision) {
  const value = normalize(decision);

  return (
    value === "do_not_retry" ||
    value === "stop_retries"
  );
}


/* =========================================================
   RECOVERY MESSAGE
   ========================================================= */

function getRecoveryMessage({
  recovered,
  recoveryStatus,
  decision,
  transaction,
}) {
  if (recovered) {
    return {
      title:
        "Payment recovered successfully",
      description: `${formatCurrency(
        transaction?.amount,
        transaction?.currency
      )} was successfully captured through Razorpay.`,
      icon: "✓",
      className: "success",
    };
  }

  if (
    recoveryStatus ===
    "waiting_for_payment"
  ) {
    return {
      title: "Recovery payment is ready",
      description:
        "The customer can complete the recovery payment securely through Razorpay.",
      icon: "↻",
      className: "",
    };
  }

  if (
    recoveryStatus === "failed"
  ) {
    return {
      title: "Recovery attempt failed",
      description:
        "The recovery payment could not be completed.",
      icon: "!",
      className: "failed",
    };
  }

  if (
    isCustomerActionDecision(decision)
  ) {
    return {
      title:
        "Customer action required",
      description:
        "The payment cannot be retried automatically until the customer resolves the issue.",
      icon: "!",
      className: "failed",
    };
  }

  if (
    isEscalatedDecision(decision)
  ) {
    return {
      title:
        "Recovery escalated for review",
      description:
        "RecoverAI determined that automatic recovery is not appropriate.",
      icon: "!",
      className: "failed",
    };
  }

  if (
    isStoppedDecision(decision)
  ) {
    return {
      title: "Recovery stopped",
      description:
        "RecoverAI blocked further automatic recovery for this transaction.",
      icon: "!",
      className: "failed",
    };
  }

  return {
    title: "Recovery is in progress",
    description:
      transaction?.failure_reason ||
      "RecoverAI is handling this failed payment.",
    icon: "↻",
    className: "",
  };
}


/* =========================================================
   COMPONENT
   ========================================================= */

export default function TransactionDetails() {
  const navigate = useNavigate();
  const { transactionId } =
    useParams();

  const [data, setData] =
    useState(null);

  const [loading, setLoading] =
    useState(true);

  const [error, setError] =
    useState("");

  const [creatingCheckout, setCreatingCheckout] =
    useState(false);

  const [checkoutError, setCheckoutError] =
    useState("");

  const [checkoutResult, setCheckoutResult] =
    useState(null);


  /* =======================================================
     LOAD TRANSACTION
     ======================================================= */

  async function loadDetails(
    showLoader = true
  ) {
    try {
      if (showLoader) {
        setLoading(true);
      }

      setError("");

      const response =
        await getTransactionDetails(
          transactionId
        );

      setData(response);
    } catch (err) {
      console.error(
        "Failed to load transaction details:",
        err
      );

      setError(
        err?.response?.data?.detail ||
          err?.message ||
          "Unable to load transaction details."
      );
    } finally {
      setLoading(false);
    }
  }


  /* =======================================================
     INITIAL LOAD
     ======================================================= */

  useEffect(() => {
    if (!transactionId) {
      setError(
        "Transaction ID is missing."
      );

      setLoading(false);

      return;
    }

    loadDetails();
  }, [transactionId]);


  /* =======================================================
     AUTO REFRESH
     ======================================================= */

  useEffect(() => {
    if (!transactionId) {
      return undefined;
    }

    const interval =
      setInterval(() => {
        loadDetails(false);
      }, 3000);

    return () => {
      clearInterval(interval);
    };
  }, [transactionId]);


  /* =======================================================
     CREATE RAZORPAY CHECKOUT
     ======================================================= */

  async function handleCreateCheckout() {
  try {
    setCreatingCheckout(true);
    setCheckoutError("");

    let result = checkoutResult;

    /*
     * If checkout has not been created yet,
     * create it through backend.
     */
    if (!result?.order_id) {
      const decisionId =
        data?.recovery?.id;

      if (!decisionId) {
        throw new Error(
          "Recovery decision is not available."
        );
      }

      result =
        await createRecoveryCheckout(
          decisionId
        );

      if (!result?.order_id) {
        throw new Error(
          "Razorpay order ID was not returned."
        );
      }

      if (!result?.key_id) {
        throw new Error(
          "Razorpay key ID was not returned."
        );
      }

      setCheckoutResult(result);

      /*
       * Refresh backend data so the
       * checkout event appears in history.
       */
      await loadDetails(false);
    }

    if (!window.Razorpay) {
      throw new Error(
        "Razorpay Checkout failed to load. Please refresh the page."
      );
    }

    if (!result?.key_id) {
      throw new Error(
        "Razorpay key ID is missing."
      );
    }

    if (!result?.order_id) {
      throw new Error(
        "Razorpay order ID is missing."
      );
    }

    const options = {
      key: result.key_id,

      amount:
        result.amount ??
        transaction.amount * 100,

      currency:
        result.currency ||
        transaction.currency ||
        "INR",

      name: "RecoverAI",

      description:
        "Secure recovery payment",

      order_id:
        result.order_id,

      handler: function (
        response
      ) {
        console.log(
          "Razorpay payment successful:",
          response
        );

        /*
         * Backend webhook remains
         * the source of truth.
         */
        loadDetails(false);
      },

      modal: {
        ondismiss:
          function () {
            setCreatingCheckout(
              false
            );

            loadDetails(false);
          },
      },

      theme: {
        color: "#e4a928",
      },
    };

    const razorpay =
      new window.Razorpay(
        options
      );

    razorpay.on(
      "payment.failed",
      function (response) {
        console.error(
          "Razorpay payment failed:",
          response
        );

        setCheckoutError(
          response?.error
            ?.description ||
            "Payment failed. Please try again."
        );

        loadDetails(false);
      }
    );

    razorpay.open();

  } catch (err) {
    console.error(
      "Failed to open recovery checkout:",
      err
    );

    setCheckoutError(
      err?.message ||
        "Unable to open recovery checkout."
    );
  } finally {
    setCreatingCheckout(false);
  }
}


  /* =======================================================
     NORMALIZED DATA
     ======================================================= */

  const transaction =
    data?.transaction || {};

  const customer =
    data?.customer || {};

  const risk =
    data?.risk || {};

  const recovery =
    data?.recovery || {};

  const attempts =
    Array.isArray(
      data?.payment_attempts
    )
      ? data.payment_attempts
      : [];

  const auditEvents =
    Array.isArray(
      data?.audit_events
    )
      ? data.audit_events
      : [];


  /* =======================================================
     DERIVED STATE
     ======================================================= */

  const recovered =
    isRecovered(data);

  const paymentStatus =
    normalize(
      transaction.status
    );

  const recoveryStatus =
    normalize(
      recovery.status
    );

  const riskLevel =
    risk.risk_level ||
    risk.riskLevel ||
    "UNKNOWN";

  const recoveryProbability =
    Number(
      risk.recovery_probability || 0
    ) * 100;

  const expectedRecovery =
    risk.expected_recovery != null
      ? risk.expected_recovery
      : Number(
          transaction.amount || 0
        ) *
        Number(
          risk.recovery_probability || 0
        );


  /* =======================================================
     FINAL PAYMENT ATTEMPT LIFECYCLE
     ======================================================= */

  const actualPaymentAttempts =
    useMemo(
      () =>
        getActualPaymentAttempts(
          attempts
        ),
      [attempts]
    );

  const checkoutEvents =
    useMemo(
      () =>
        getCheckoutEvents(
          attempts
        ),
      [attempts]
    );

  const supersededEvents =
    useMemo(
      () =>
        attempts.filter(
          isSuperseded
        ),
      [attempts]
    );

  const actualAttemptCount =
    actualPaymentAttempts.length;

  const nextPaymentAttemptNumber =
    getNextPaymentAttemptNumber(
      attempts
    );

  const latestActualAttempt =
    actualPaymentAttempts.length > 0
      ? actualPaymentAttempts[
          actualPaymentAttempts.length - 1
        ]
      : null;

  const latestCheckout =
    checkoutEvents.length > 0
      ? checkoutEvents[
          checkoutEvents.length - 1
        ]
      : null;

  const hasCheckout =
    checkoutEvents.length > 0;

  const retryDecision =
    isRetryDecision(
      recovery.decision
    );


  /* =======================================================
     RECOVERY MESSAGE
     ======================================================= */

  const recoveryMessage =
    getRecoveryMessage({
      recovered,
      recoveryStatus,
      decision:
        recovery.decision,
      transaction,
    });


  /* =======================================================
     RECOVERY JOURNEY
     ======================================================= */

  const recoveryJourney =
    useMemo(() => {
      const hasRisk =
        risk?.risk_score != null;

      const hasDecision =
        Boolean(
          recovery?.decision
        );

      const journey = [
        {
          key: "failed",

          title:
            "Payment Failed",

          description:
            transaction.failure_reason ||
            "Original payment was unsuccessful.",

          state:
            paymentStatus ===
            "captured"
              ? "completed"
              : "active",
        },

        {
          key: "analysis",

          title:
            "AI Assessment",

          description:
            hasRisk
              ? `RecoverAI assessed the payment with a ${Math.round(
                  Number(
                    risk.risk_score
                  )
                )}/100 risk score.`
              : "RecoverAI is assessing the payment.",

          state:
            hasRisk
              ? "completed"
              : "pending",
        },

        {
          key: "decision",

          title:
            "Recovery Decision",

          description:
            hasDecision
              ? pretty(
                  recovery.decision
                )
              : "Decision pending",

          state:
            hasDecision
              ? "completed"
              : "pending",
        },
      ];


      /*
       * IMPORTANT:
       *
       * Razorpay checkout is shown in
       * the journey ONLY when the
       * policy actually selected
       * RETRY_PAYMENT.
       */

      if (retryDecision) {
        journey.push({
          key: "checkout",

          title:
            "Razorpay Checkout",

          description:
            latestCheckout?.provider_order_id
              ? `Order ${latestCheckout.provider_order_id}`
              : "Waiting for checkout",

          state:
            hasCheckout
              ? "completed"
              : "pending",
        });

        journey.push({
          key: "captured",

          title:
            "Payment Recovered",

          description:
            recovered
              ? "Payment successfully captured through Razorpay."
              : "Waiting for successful payment.",

          state:
            recovered
              ? "completed"
              : "pending",
        });

        return journey;
      }


      /*
       * Customer action path.
       */

      if (
        isCustomerActionDecision(
          recovery.decision
        )
      ) {
        journey.push({
          key: "customer-action",

          title:
            "Customer Action Required",

          description:
            "Customer must resolve the payment issue before recovery can continue.",

          state:
            "active",
        });

        return journey;
      }


      /*
       * Escalation path.
       */

      if (
        isEscalatedDecision(
          recovery.decision
        )
      ) {
        journey.push({
          key: "escalated",

          title:
            "Manual Review",

          description:
            "Recovery has been escalated for manual review.",

          state:
            "active",
        });

        return journey;
      }


      /*
       * Safety stop path.
       */

      if (
        isStoppedDecision(
          recovery.decision
        )
      ) {
        journey.push({
          key: "stopped",

          title:
            "Recovery Stopped",

          description:
            recovery.decision ===
            "STOP_RETRIES"
              ? "Maximum payment attempts reached. Further automatic retries are blocked."
              : "Automatic recovery is blocked by the safety policy.",

          state:
            "active",
        });

        return journey;
      }


      return journey;
    }, [
      transaction.failure_reason,
      paymentStatus,
      risk?.risk_score,
      recovery?.decision,
      recovery?.status,
      retryDecision,
      latestCheckout,
      hasCheckout,
      recovered,
    ]);


  /* =======================================================
     LOADING
     ======================================================= */

  if (loading) {
    return (
      <div className="transaction-details-page">
        <div className="details-loading">
          Loading transaction details...
        </div>
      </div>
    );
  }


  /* =======================================================
     ERROR
     ======================================================= */

  if (error) {
    return (
      <div className="transaction-details-page">
        <button
          type="button"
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
      </div>
    );
  }


  /* =======================================================
     MAIN UI
     ======================================================= */

  return (
    <div className="transaction-details-page">

      {/* ===================================================
          BACK
          =================================================== */}

      <button
        type="button"
        className="back-button"
        onClick={() =>
          navigate("/transactions")
        }
      >
        ← Back to Transactions
      </button>


      {/* ===================================================
          HEADER
          =================================================== */}

      <div className="details-header">

        <div>
          <p className="eyebrow">
            PAYMENT RECOVERY
          </p>

          <h1>
            {formatCurrency(
              transaction.amount,
              transaction.currency
            )}
          </h1>

          <div className="details-subtitle">
            <span className="mono">
              {transaction.external_payment_id ||
                "—"}
            </span>

            <span className="dot">
              •
            </span>

            <span>
              {transaction.payment_method ||
                "—"}
            </span>
          </div>
        </div>


        {/* STATUS */}

        <div className="transaction-status">

          <span className="status-label">
            Payment Status
          </span>

          <span
            className={
              `payment-status-large ${paymentStatus}`
            }
          >
            <span className="large-status-dot" />

            {pretty(
              transaction.status
            )}
          </span>

          {recovered && (
            <span className="recovered-label">
              ✓ Successfully recovered
            </span>
          )}
        </div>

      </div>


      {/* ===================================================
          MAIN RESULT BANNER
          =================================================== */}

      <div
        className={
          `recovery-result-banner ${recoveryMessage.className}`
        }
      >
        <div className="result-icon">
          {recoveryMessage.icon}
        </div>

        <div>
          <strong>
            {recoveryMessage.title}
          </strong>

          <span>
            {recoveryMessage.description}
          </span>
        </div>
      </div>


      {/* ===================================================
          RECOVERY JOURNEY
          =================================================== */}

      <section className="journey-card">

        <div className="section-heading">
          <div>
            <p className="card-eyebrow">
              RECOVERY JOURNEY
            </p>

            <h2>
              From failed payment to recovery
            </h2>
          </div>
        </div>


        <div className="journey">

          {recoveryJourney.map(
            (step, index) => (
              <div
                key={step.key}
                className={
                  `journey-step ${step.state}`
                }
              >

                <div className="journey-marker">
                  {step.state ===
                  "completed"
                    ? "✓"
                    : index + 1}
                </div>


                <div className="journey-content">
                  <strong>
                    {step.title}
                  </strong>

                  <span>
                    {step.description}
                  </span>
                </div>


                {index <
                  recoveryJourney.length -
                    1 && (
                  <div
                    className={
                      `journey-line ${
                        step.state ===
                        "completed"
                          ? "completed"
                          : ""
                      }`
                    }
                  />
                )}

              </div>
            )
          )}

        </div>
      </section>


      {/* ===================================================
          QUICK SUMMARY
          =================================================== */}

      <section className="summary-grid">

        <div className="summary-card">
          <span>
            PAYMENT
          </span>

          <strong
            className={
              paymentStatus ===
              "captured"
                ? "success-text"
                : "warning-text"
            }
          >
            {pretty(
              transaction.status
            )}
          </strong>

          <small>
            Current transaction status
          </small>
        </div>


        <div className="summary-card">
          <span>
            RECOVERY
          </span>

          <strong
            className={
              recoveryStatus ===
              "completed"
                ? "success-text"
                : "warning-text"
            }
          >
            {pretty(
              recovery.status
            )}
          </strong>

          <small>
            Automated recovery status
          </small>
        </div>


        <div className="summary-card">
          <span>
            AI RISK
          </span>

          <strong>
            {riskLevel}
          </strong>

          <small>
            Score{" "}
            {risk.risk_score != null
              ? Math.round(
                  Number(
                    risk.risk_score
                  )
                )
              : "—"}{" "}
            / 100
          </small>
        </div>


        <div className="summary-card">
          <span>
            RECOVERY PROBABILITY
          </span>

          <strong>
            {recoveryProbability.toFixed(
              0
            )}
            %
          </strong>

          <small>
            Estimated by{" "}
            {risk.model_version ||
              "AI model"}
          </small>
        </div>

      </section>


      {/* ===================================================
          WHAT HAPPENED
          =================================================== */}

      <section className="details-card full-width">

        <div className="card-heading">

          <div>
            <p className="card-eyebrow">
              RECOVERY SUMMARY
            </p>

            <h2>
              What RecoverAI decided
            </h2>
          </div>


          {recovery.decision && (
            <span
              className={
                `decision-badge ${getDecisionClass(
                  recovery.decision
                )}`
              }
            >
              {pretty(
                recovery.decision
              )}
            </span>
          )}

        </div>


        <div className="summary-detail-grid">

          <div>
            <span>
              Recovery Decision
            </span>

            <strong>
              {pretty(
                recovery.decision
              )}
            </strong>
          </div>


          <div>
            <span>
              Priority
            </span>

            <strong>
              {recovery.priority ??
                "—"}
            </strong>
          </div>


          <div>
            <span>
              Expected Recovery
            </span>

            <strong>
              {formatCurrency(
                expectedRecovery,
                transaction.currency
              )}
            </strong>
          </div>


          <div>
            <span>
              Recovery Probability
            </span>

            <strong>
              {recoveryProbability.toFixed(
                1
              )}
              %
            </strong>
          </div>


          <div>
            <span>
              Scheduled At
            </span>

            <strong>
              {formatDate(
                recovery.scheduled_at
              )}
            </strong>
          </div>


          <div>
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


        <div className="decision-reason">

          <span>
            Why this action?
          </span>

          <p>
            {recovery.reason ||
              "No policy explanation is available."}
          </p>

        </div>

      </section>


      {/* ===================================================
          CUSTOMER + PAYMENT
          =================================================== */}

      <div className="details-grid">

        {/* CUSTOMER */}

        <section className="details-card">

          <div className="card-heading">
            <div>
              <p className="card-eyebrow">
                CUSTOMER
              </p>

              <h2>
                Customer Information
              </h2>
            </div>
          </div>


          <div className="info-list">

            <div className="info-row">
              <span>
                Name
              </span>

              <strong>
                {customer.name ||
                  "—"}
              </strong>
            </div>


            <div className="info-row">
              <span>
                Email
              </span>

              <strong>
                {customer.email ||
                  "—"}
              </strong>
            </div>


            <div className="info-row">
              <span>
                Phone
              </span>

              <strong>
                {customer.phone ||
                  "—"}
              </strong>
            </div>

          </div>

        </section>


        {/* PAYMENT */}

        <section className="details-card">

          <div className="card-heading">
            <div>
              <p className="card-eyebrow">
                PAYMENT
              </p>

              <h2>
                Transaction Information
              </h2>
            </div>
          </div>


          <div className="info-list">

            <div className="info-row">
              <span>
                Transaction ID
              </span>

              <strong className="mono">
                {transaction.id ||
                  "—"}
              </strong>
            </div>


            <div className="info-row">
              <span>
                Payment ID
              </span>

              <strong className="mono">
                {transaction.external_payment_id ||
                  "—"}
              </strong>
            </div>


            <div className="info-row">
              <span>
                Amount
              </span>

              <strong>
                {formatCurrency(
                  transaction.amount,
                  transaction.currency
                )}
              </strong>
            </div>


            <div className="info-row">
              <span>
                Payment Method
              </span>

              <strong>
                {transaction.payment_method ||
                  "—"}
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

        </section>

      </div>


      {/* ===================================================
          AI ASSESSMENT
          =================================================== */}

      <section className="details-card full-width">

        <div className="card-heading">

          <div>
            <p className="card-eyebrow">
              AI ASSESSMENT
            </p>

            <h2>
              Recovery Risk
            </h2>
          </div>


          <span
            className={
              `risk-badge ${getRiskClass(
                riskLevel
              )}`
            }
          >
            {riskLevel}
          </span>

        </div>


        <div className="risk-metrics">

          <div className="metric">
            <span>
              Risk Score
            </span>

            <strong>
              {risk.risk_score != null
                ? Math.round(
                    Number(
                      risk.risk_score
                    )
                  )
                : "—"}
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
              {recoveryProbability.toFixed(
                1
              )}
              %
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
              {formatCurrency(
                expectedRecovery,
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
              "No model reasoning available."}
          </p>
        </div>


        <div className="model-info">
          <span>
            Model
          </span>

          <strong>
            {risk.model_version ||
              "—"}
          </strong>
        </div>

      </section>


      

      {(retryDecision &&
        !recovered &&
        recoveryStatus !==
          "completed" )&& (

        <section className="details-card full-width">

          <div className="card-heading">

            <div>
              <p className="card-eyebrow">
                RECOVERY ACTION
              </p>

              <h2>
                Customer Recovery Checkout
              </h2>
            </div>

          </div>


          <div className="checkout-action">

            <div>

              <strong>
                {recoveryStatus ===
                "waiting_for_payment"
                  ? "Recovery payment is ready"
                  : "Create a secure recovery checkout"}
              </strong>

              <span>
                Customer can complete the
                recovery payment securely
                through Razorpay.
              </span>

            </div>


            <button
  type="button"
  className="checkout-button"
  onClick={handleCreateCheckout}
  disabled={creatingCheckout}
>
  {creatingCheckout
    ? "Opening..."
    : hasCheckout
    ? "Open Recovery Checkout"
    : "Create Recovery Checkout"}
</button>

          </div>


          {checkoutError && (
            <div className="checkout-error">
              {checkoutError}
            </div>
          )}


          {checkoutResult && (
            <div className="checkout-result">

              <span>
                Recovery checkout created
              </span>

              <strong>
                Order:{" "}
                {checkoutResult.order_id ||
                  "—"}
              </strong>

              <strong>
                Next Payment Attempt:{" "}
                {checkoutResult.attempt_number ||
                  nextPaymentAttemptNumber}
              </strong>

            </div>
          )}

        </section>
      )}


      {/* ===================================================
          PAYMENT HISTORY
          =================================================== */}

      <section className="details-card full-width">

        <div className="card-heading">

          <div>
            <p className="card-eyebrow">
              PAYMENT HISTORY
            </p>

            <h2>
              Payment Attempts
            </h2>
          </div>


          <span className="attempt-count">
            {actualAttemptCount} actual{" "}
            payment{" "}
            {actualAttemptCount === 1
              ? "attempt"
              : "attempts"}
          </span>

        </div>


        {actualPaymentAttempts.length ===
        0 ? (

          <div className="no-data">
            No actual payment attempts
            recorded.
          </div>

        ) : (

          <div className="attempts-list">

            {actualPaymentAttempts.map(
              (attempt, index) => {

                const status =
                  normalize(
                    attempt.status
                  );

                const isCaptured =
                  status ===
                  "captured";

                const isFailed =
                  status ===
                  "failed";

                return (
                  <div
                    key={
                      attempt.id ||
                      `${attempt.attempt_number}-${index}`
                    }
                    className={
                      `attempt-item ${
                        isCaptured
                          ? "attempt-success"
                          : ""
                      }`
                    }
                  >

                    <div className="attempt-number">
                      {isCaptured
                        ? "✓"
                        : index + 1}
                    </div>


                    <div className="attempt-main">

                      <div className="attempt-title-row">

                        <strong>
                          Payment Attempt #
                          {attempt.attempt_number ||
                            index + 1}
                        </strong>


                        <span
                          className={
                            `attempt-status ${getAttemptClass(
                              status
                            )}`
                          }
                        >
                          {pretty(
                            attempt.status
                          )}
                        </span>

                      </div>


                      <p>
                        {isCaptured
                          ? "Payment was successfully captured."
                          : isFailed
                          ? attempt.failure_reason ||
                            "Payment attempt failed."
                          : "Payment attempt recorded."}
                      </p>


                      <div className="attempt-meta">

                        {attempt.provider_order_id && (
                          <span>
                            Order:{" "}
                            <strong className="mono">
                              {
                                attempt.provider_order_id
                              }
                            </strong>
                          </span>
                        )}


                        {attempt.provider_payment_id && (
                          <span>
                            Payment:{" "}
                            <strong className="mono">
                              {
                                attempt.provider_payment_id
                              }
                            </strong>
                          </span>
                        )}


                        <span>
                          {formatDate(
                            attempt.attempted_at
                          )}
                        </span>

                      </div>

                    </div>

                  </div>
                );
              }
            )}

          </div>
        )}


        {/* =================================================
            CHECKOUT EVENTS
            ================================================= */}

        {checkoutEvents.length > 0 && (
          <div
            className="checkout-history"
            style={{
              marginTop: "24px",
            }}
          >

            <div
              className="card-eyebrow"
              style={{
                marginBottom: "12px",
              }}
            >
              RECOVERY CHECKOUTS
            </div>


            {checkoutEvents.map(
              (checkout, index) => {

                const nextAttempt =
                  Number(
                    checkout.attempt_number ||
                      getNextPaymentAttemptNumber(
                        attempts
                      )
                  );

                return (
                  <div
                    key={
                      checkout.id ||
                      `checkout-${index}`
                    }
                    className="attempt-item"
                  >

                    <div className="attempt-number">
                      ↻
                    </div>


                    <div className="attempt-main">

                      <div className="attempt-title-row">

                        <strong>
                          Checkout Created
                        </strong>

                        <span className="attempt-status pending">
                          CHECKOUT
                        </span>

                      </div>


                      <p>
                        Payment checkout created.
                        This is not counted as an
                        actual payment attempt.
                      </p>


                      <div className="attempt-meta">

                        <span>
                          Next Payment Attempt:{" "}
                          <strong>
                            #{nextAttempt}
                          </strong>
                        </span>


                        {checkout.provider_order_id && (
                          <span>
                            Order:{" "}
                            <strong className="mono">
                              {
                                checkout.provider_order_id
                              }
                            </strong>
                          </span>
                        )}


                        <span>
                          {formatDate(
                            checkout.attempted_at
                          )}
                        </span>

                      </div>

                    </div>

                  </div>
                );
              }
            )}

          </div>
        )}


        {/* =================================================
            SUPERSEDED CHECKOUTS
            ================================================= */}

        {supersededEvents.length > 0 && (
          <div
            style={{
              marginTop: "20px",
              opacity: 0.75,
            }}
          >

            <div
              className="card-eyebrow"
              style={{
                marginBottom: "10px",
              }}
            >
              SUPERSEDED CHECKOUTS
            </div>


            {supersededEvents.map(
              (attempt, index) => (
                <div
                  key={
                    attempt.id ||
                    `superseded-${index}`
                  }
                  className="attempt-item"
                >

                  <div className="attempt-number">
                    —
                  </div>

                  <div className="attempt-main">

                    <div className="attempt-title-row">
                      <strong>
                        Checkout Superseded
                      </strong>
                    </div>

                    <p>
                      This checkout was
                      replaced and did not
                      count as a payment
                      attempt.
                    </p>

                  </div>

                </div>
              )
            )}

          </div>
        )}

      </section>


      {/* ===================================================
          POLICY EXPLANATION
          =================================================== */}

      <section className="details-card full-width">

        <div className="card-heading">

          <div>
            <p className="card-eyebrow">
              POLICY EXPLANATION
            </p>

            <h2>
              Why RecoverAI chose this action
            </h2>
          </div>

        </div>


        <div className="decision-reason">

          <p>
            {recovery.reason ||
              "No policy explanation is available."}
          </p>

        </div>


        <div className="policy-meta">

          <span>
            Policy Version
          </span>

          <strong>
            {recovery.policy_version ||
              "—"}
          </strong>

        </div>

      </section>


      {/* ===================================================
          AUDIT TRAIL
          =================================================== */}

      <section className="details-card full-width audit-card">

        <div className="card-heading">

          <div>
            <p className="card-eyebrow">
              AUDIT TRAIL
            </p>

            <h2>
              Technical Recovery Timeline
            </h2>
          </div>


          <span className="audit-note">
            Technical history
          </span>

        </div>


        {auditEvents.length === 0 ? (

          <div className="no-data">
            No audit events recorded.
          </div>

        ) : (

          <div className="audit-list">

            {auditEvents.map(
              (event, index) => (

                <div
                  key={
                    event.id ||
                    `${event.event_type}-${index}`
                  }
                  className="audit-item"
                >

                  <div className="audit-marker">
                    <span />
                  </div>


                  <div className="audit-content">

                    <div className="audit-top">

                      <strong>
                        {pretty(
                          event.event_type
                        )}
                      </strong>

                      <span>
                        {formatDate(
                          event.created_at
                        )}
                      </span>

                    </div>


                    <div className="audit-source">

                      {event.source ||
                        "System"}

                      {event.model_version && (
                        <>
                          {" "}
                          • Model:{" "}
                          {
                            event.model_version
                          }
                        </>
                      )}

                    </div>


                    {event.details && (
                      <p>
                        {event.details}
                      </p>
                    )}

                  </div>

                </div>
              )
            )}

          </div>
        )}

      </section>

    </div>
  );
}