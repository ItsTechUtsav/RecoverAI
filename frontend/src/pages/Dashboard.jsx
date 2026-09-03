import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import Topbar from "../components/Topbar";

import {
  getDashboardMetrics,
  runBatchRecovery,
  getRecoveryBatches,
} from "../services/api";


function Dashboard() {

  const navigate = useNavigate();

  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // =========================================================
  // BATCH RECOVERY STATE
  // =========================================================

  const [batch, setBatch] = useState(null);
  const [batchLoading, setBatchLoading] = useState(false);
  const [batchError, setBatchError] = useState("");
  const [batchHistory, setBatchHistory] = useState([]);


  // =========================================================
  // LOAD DASHBOARD
  // =========================================================

  useEffect(() => {

    async function loadDashboard() {

      try {

        setLoading(true);
        setError("");

        const data =
          await getDashboardMetrics();

        const batches =
          await getRecoveryBatches();

        setDashboard(data);
        const meaningfulBatches = Array.isArray(batches)
          ? batches.filter(
              (item) => Number(item.transactions_evaluated || 0) > 0
            )
          : [];

        setBatchHistory(meaningfulBatches);

        /* Show latest meaningful batch when dashboard opens. */
        if (meaningfulBatches.length > 0) {
          setBatch(meaningfulBatches[0]);
        } else {
          setBatch(null);
        }

      } catch (err) {

        setError(
          err.message ||
          "Failed to load dashboard."
        );

      } finally {

        setLoading(false);

      }

    }

    loadDashboard();

  }, []);


  // =========================================================
  // RUN BATCH RECOVERY
  // =========================================================

  async function handleRunBatch() {

    try {

      setBatchLoading(true);
      setBatchError("");

      const result =
        await runBatchRecovery(100);

      // Ignore empty runs in the dashboard UI.
      if (Number(result?.transactions_evaluated || 0) > 0) {
        setBatch(result);
      } else {
        setBatchError(
          "No eligible failed transactions were available for this batch."
        );
        setBatch(null);
      }


      // Refresh dashboard metrics

      const dashboardData =
        await getDashboardMetrics();


      // Refresh batch history

      const batches =
        await getRecoveryBatches();


      setDashboard(
        dashboardData
      );

      const meaningfulBatches = Array.isArray(batches)
        ? batches.filter(
            (item) => Number(item.transactions_evaluated || 0) > 0
          )
        : [];

      setBatchHistory(meaningfulBatches);


    } catch (err) {

      setBatchError(
        err.message ||
        "Failed to run recovery batch."
      );

    } finally {

      setBatchLoading(false);

    }

  }


  // =========================================================
  // LOADING STATE
  // =========================================================

  if (loading) {

    return (

      <>

        <Topbar
          title="Recovery overview"
          breadcrumb="Overview"
        />

        <section className="content">

          <div className="panel">

            <div className="panel-header">

              <div>

                <h3>
                  Loading dashboard...
                </h3>

                <p>
                  Fetching the latest recovery data.
                </p>

              </div>

            </div>

          </div>

        </section>

      </>

    );

  }


  // =========================================================
  // ERROR STATE
  // =========================================================

  if (error) {

    return (

      <>

        <Topbar
          title="Recovery overview"
          breadcrumb="Overview"
        />

        <section className="content">

          <div className="panel">

            <div className="panel-header">

              <div>

                <h3>
                  Unable to load dashboard
                </h3>

                <p>
                  {error}
                </p>

              </div>

            </div>

          </div>

        </section>

      </>

    );

  }


  if (!dashboard) {
    return null;
  }


  // =========================================================
  // DASHBOARD DATA
  // =========================================================

  const transactions =
    dashboard.recent_failed_payments || [];

  const decisions =
    dashboard.decision_distribution || {};
  
  const stoppedDecisions =
    (decisions.stopped || 0) +
    (decisions.do_not_retry || 0);


  // =========================================================
  // CURRENCY FORMATTER
  // =========================================================

  const formatCurrency = (amount) => {

    return new Intl.NumberFormat(
      "en-IN",
      {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0,
      }
    ).format(amount || 0);

  };


  // =========================================================
  // RISK HELPERS
  // =========================================================

  const getRiskLevel = (risk) => {

    if (!risk) {
      return "Unknown";
    }

    return (
      risk.level ||
      risk.risk_level ||
      "Unknown"
    );

  };


  const getRiskScore = (risk) => {

    if (!risk) {
      return null;
    }

    const score =
      risk.score ??
      risk.risk_score;

    if (
      score === null ||
      score === undefined
    ) {
      return null;
    }

    return score;

  };


  const getRecoveryProbability = (risk) => {

    if (!risk) {
      return null;
    }

    const probability =
      risk.recovery_probability ??
      risk.recoveryProbability;

    if (
      probability === null ||
      probability === undefined
    ) {
      return null;
    }

    /*
     * Backend normally stores probability
     * between 0 and 1.
     *
     * Safely handle 0-100 values too.
     */

    if (probability <= 1) {
      return probability * 100;
    }

    return probability;

  };


  // =========================================================
  // RECOVERY STATUS
  // =========================================================

  const getRecoveryStatus = (recovery) => {

    if (!recovery) {
      return "No decision";
    }


    // Actual execution states always win

    if (
      recovery.status === "completed"
    ) {
      return "Recovered";
    }


    if (
      recovery.status === "failed"
    ) {
      return "Recovery failed";
    }


    if (
      recovery.status === "processing"
    ) {
      return "Processing";
    }


    // Decision-aware states

    switch (recovery.decision) {

      case "RETRY_PAYMENT":

        if (
          recovery.status ===
          "waiting_for_payment"
        ) {
          return "Awaiting payment";
        }

        return "Retry scheduled";


      case "REQUEST_CUSTOMER_ACTION":

        return "Customer action required";


      case "ESCALATE":

        return "Manual review";


      case "DO_NOT_RETRY":

        return "Stopped by safety policy";


      case "STOP_RETRIES":

        return "Stopped — max attempts";


      default:

        return (
          recovery.status ||
          "Unknown"
        );

    }

  };


  // =========================================================
  // DECISION DISPLAY
  // =========================================================

  const getDecisionLabel = (decision) => {

    if (!decision) {
      return "No decision";
    }

    return decision
      .replaceAll("_", " ");

  };


  // =========================================================
  // DECISION CSS CLASS
  // =========================================================

  const getDecisionClass = (decision) => {

    if (!decision) {
      return "unknown";
    }

    return decision
      .toLowerCase()
      .replaceAll("_", "-");

  };


  // =========================================================
  // BATCH HISTORY AGGREGATES
  // =========================================================

  const meaningfulBatchHistory = batchHistory.filter(
    (item) => Number(item.transactions_evaluated || 0) > 0
  );


  const totalBatchEvaluated =
    meaningfulBatchHistory.reduce(
      (sum, item) =>
        sum +
        Number(
          item.transactions_evaluated || 0
        ),
      0
    );


  const totalBatchRisk =
    meaningfulBatchHistory.reduce(
      (sum, item) =>
        sum +
        Number(
          item.revenue_at_risk || 0
        ),
      0
    );


  const totalBatchRecovered =
    meaningfulBatchHistory.reduce(
      (sum, item) =>
        sum +
        Number(
          item.recovered || 0
        ),
      0
    );


  const totalBatchRevenueRecovered =
    meaningfulBatchHistory.reduce(
      (sum, item) =>
        sum +
        Number(
          item.revenue_recovered || 0
        ),
      0
    );


  const overallBatchRecoveryRate =
    totalBatchEvaluated > 0
      ? (
          totalBatchRecovered /
          totalBatchEvaluated
        ) *
        100
      : 0;


  // =========================================================
  // RENDER
  // =========================================================

  return (

    <>

      <Topbar
        title="Recovery overview"
        breadcrumb="Overview"
      />


      <section className="content">


        {/* =====================================================
            WELCOME
        ===================================================== */}

        <div className="welcome-row">

          <div>

            <h2>
              Good evening, Utsav
            </h2>

            <p>
              Monitor failed payments and track revenue recovery.
            </p>

          </div>


          <button className="date-button">

            Last 30 days

            <span>
              ⌄
            </span>

          </button>

        </div>


        {/* =====================================================
            STATS
        ===================================================== */}

        <section className="stats-grid">


          <div className="stat-card">

            <div className="stat-label">
              Revenue at risk
            </div>

            <div className="stat-value">

              {formatCurrency(
                dashboard.revenue_at_risk
              )}

            </div>

            <div className="stat-meta neutral">
              Failed transaction value
            </div>

          </div>


          <div className="stat-card">

            <div className="stat-label">
              Recoveries
            </div>

            <div className="stat-value">
              {dashboard.recoveries}
            </div>

            <div className="stat-meta positive">
              Completed recoveries
            </div>

          </div>


          <div className="stat-card">

            <div className="stat-label">
              Recovery rate
            </div>

            <div className="stat-value">

              {dashboard.recovery_rate}%

            </div>

            <div className="stat-meta positive">
              Successful recovery decisions
            </div>

          </div>


          <div className="stat-card">

            <div className="stat-label">
              Pending recovery
            </div>

            <div className="stat-value">
              {dashboard.pending_recovery}
            </div>

            <div className="stat-meta neutral">
              Awaiting recovery action
            </div>

          </div>


        </section>


        {/* =====================================================
            MAIN DASHBOARD GRID
        ===================================================== */}

        <section className="dashboard-grid">


          {/* ===================================================
              RECOVERY PERFORMANCE
          =================================================== */}

          <div className="panel recovery-panel">

            <div className="panel-header">

              <div>

                <h3>
                  Recovery performance
                </h3>

                <p>
                  Recovered revenue over the last 30 days
                </p>

              </div>

              <span className="panel-period">
                30 days
              </span>

            </div>


            <div className="chart-area">

              <div className="chart-y-axis">

                <span>₹10k</span>
                <span>₹7.5k</span>
                <span>₹5k</span>
                <span>₹2.5k</span>
                <span>₹0</span>

              </div>


              <div className="chart">

                <div className="chart-grid-line line-1"></div>
                <div className="chart-grid-line line-2"></div>
                <div className="chart-grid-line line-3"></div>
                <div className="chart-grid-line line-4"></div>


                <svg
                  className="chart-line"
                  viewBox="0 0 700 220"
                  preserveAspectRatio="none"
                >

                  <polyline
                    points="
                      0,180
                      55,165
                      110,172
                      165,140
                      220,150
                      275,118
                      330,130
                      385,105
                      440,112
                      495,78
                      550,88
                      610,54
                      700,34
                    "
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="3"
                  />

                </svg>


                <div className="chart-labels">

                  <span>Aug 01</span>
                  <span>Aug 08</span>
                  <span>Aug 15</span>
                  <span>Aug 22</span>

                </div>

              </div>

            </div>

          </div>


          {/* ===================================================
              RECOVERY DECISIONS
          =================================================== */}

          <div className="panel decision-panel">

            <div className="panel-header">

              <div>

                <h3>
                  Recovery decisions
                </h3>

                <p>
                  Current decision distribution
                </p>

              </div>

            </div>


            <div className="decision-list">


              <div className="decision-row">

                <div className="decision-info">

                  <span className="decision-marker retry"></span>

                  <span>
                    Retry payment
                  </span>

                </div>

                <strong>
                  {decisions.retry_payment || 0}
                </strong>

              </div>


              <div className="decision-row">

                <div className="decision-info">

                  <span className="decision-marker action"></span>

                  <span>
                    Customer action
                  </span>

                </div>

                <strong>
                  {decisions.customer_action || 0}
                </strong>

              </div>


              <div className="decision-row">

                <div className="decision-info">

                  <span className="decision-marker escalate"></span>

                  <span>
                    Escalated
                  </span>

                </div>

                <strong>
                  {decisions.escalated || 0}
                </strong>

              </div>


              <div className="decision-row">

                <div className="decision-info">

                  <span className="decision-marker stopped"></span>

                  <span>
                    Stopped
                  </span>

                </div>

                <strong>
                  {decisions.stopped || 0}
                </strong>

              </div>


            </div>


            <div className="decision-total">

              <span>
                Total decisions
              </span>

              <strong>
                {dashboard.total_decisions}
              </strong>

            </div>

          </div>


        </section>


        {/* =====================================================
            BATCH RECOVERY
        ===================================================== */}

        <section className="panel batch-recovery-panel">

          <div className="panel-header">

            <div>

              <h3>
                Batch recovery
              </h3>

              <p>
                Measure AI-driven recovery across failed payments
              </p>

            </div>


            <button
              className="primary-button"
              onClick={handleRunBatch}
              disabled={batchLoading}
            >

              {batchLoading
                ? "Running batch..."
                : "Run Batch Recovery"}

            </button>

          </div>


          {/* Batch error */}

          {batchError && (

            <div className="batch-error">

              {batchError}

            </div>

          )}


          {/* No batch yet */}

          {!batch &&
            !batchLoading &&
            !batchError && (

              <div className="batch-empty">

                <strong>
                  No batch run yet
                </strong>

                <span>
                  Run a batch to measure recovery performance.
                </span>

              </div>

            )}


          {/* Batch results */}

          {batch && (

            <>

              {/* =================================================
                  PRIMARY BATCH METRICS
              ================================================= */}

              <div className="batch-stats-grid">


                <div className="batch-stat">

                  <span className="batch-stat-label">
                    Transactions evaluated
                  </span>

                  <strong>
                    {batch.transactions_evaluated}
                  </strong>

                </div>


                <div className="batch-stat">

                  <span className="batch-stat-label">
                    Revenue at risk
                  </span>

                  <strong>
                    {formatCurrency(
                      batch.revenue_at_risk
                    )}
                  </strong>

                </div>


                <div className="batch-stat">

                  <span className="batch-stat-label">
                    Recovered
                  </span>

                  <strong>
                    {batch.recovered ?? 0}
                  </strong>

                </div>


                <div className="batch-stat">

                  <span className="batch-stat-label">
                    Revenue recovered
                  </span>

                  <strong>
                    {formatCurrency(
                      batch.revenue_recovered
                    )}
                  </strong>

                </div>


                <div className="batch-stat">

                  <span className="batch-stat-label">
                    Recovery rate
                  </span>

                  <strong>
                    {batch.recovery_rate ?? 0}%
                  </strong>

                </div>


              </div>


              {/* =================================================
                  ACTION DISTRIBUTION
              ================================================= */}

              <div className="batch-action-grid">


                <div className="batch-action retry">

                  <span>
                    Auto retry
                  </span>

                  <strong>
                    {batch.auto_retry || 0}
                  </strong>

                </div>


                <div className="batch-action customer">

                  <span>
                    Customer action
                  </span>

                  <strong>
                    {batch.customer_action || 0}
                  </strong>

                </div>


                <div className="batch-action escalate">

                  <span>
                    Escalated
                  </span>

                  <strong>
                    {batch.escalated || 0}
                  </strong>

                </div>


                <div className="batch-action stopped">

                  <span>
                    Stopped
                  </span>

                  <strong>
                    {batch.stopped || 0}
                  </strong>

                </div>


              </div>


              {/* =================================================
                  BATCH FOOTER
              ================================================= */}

              <div className="batch-footer">


                <div>

                  <span>
                    Batch status
                  </span>

                  <strong>
                    {batch.status}
                  </strong>

                </div>


                <div>

                  <span>
                    Batch ID
                  </span>

                  <strong>
                    {batch.id}
                  </strong>

                </div>


                <span className="batch-simulation-note">

                  Simulation based on AI recovery probability.
                  No live payment was executed.

                </span>


              </div>

            </>

          )}

        </section>


        {/* =====================================================
            BATCH HISTORY
        ===================================================== */}

        <section className="panel batch-history-panel">

          <div className="panel-header">

            <div>

              <h3>
                Batch recovery history
              </h3>

              <p>
                Historical AI recovery performance across batches
              </p>

            </div>

          </div>


          {meaningfulBatchHistory.length === 0 ? (

            <div className="batch-empty">

              <strong>
                No batch history yet
              </strong>

              <span>
                Run a recovery batch to start building history.
              </span>

            </div>

          ) : (

            <>

              {/* =================================================
                  AGGREGATE PERFORMANCE
              ================================================= */}

              <div className="batch-history-summary">


                <div className="batch-history-summary-item">

                  <span>
                    Total evaluated
                  </span>

                  <strong>
                    {totalBatchEvaluated}
                  </strong>

                </div>


                <div className="batch-history-summary-item">

                  <span>
                    Revenue at risk
                  </span>

                  <strong>
                    {formatCurrency(
                      totalBatchRisk
                    )}
                  </strong>

                </div>


                <div className="batch-history-summary-item">

                  <span>
                    Total recovered
                  </span>

                  <strong>
                    {totalBatchRecovered}
                  </strong>

                </div>


                <div className="batch-history-summary-item">

                  <span>
                    Revenue recovered
                  </span>

                  <strong>
                    {formatCurrency(
                      totalBatchRevenueRecovered
                    )}
                  </strong>

                </div>


              </div>


              {/* Overall recovery rate */}

              <div className="batch-history-overall">

                <span>
                  Overall batch recovery rate
                </span>

                <strong>
                  {overallBatchRecoveryRate.toFixed(1)}%
                </strong>

              </div>


              {/* =================================================
                  HISTORY LIST
              ================================================= */}

              <div className="batch-history-list">

                {meaningfulBatchHistory.map(
                  (historyBatch) => (

                    <div
                      className="batch-history-card"
                      key={historyBatch.id}
                      role="button"
                      tabIndex={0}
                      onClick={() =>
                        navigate(
                          `/recovery/batches/${historyBatch.id}`
                        )
                      }
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          navigate(
                            `/recovery/batches/${historyBatch.id}`
                          );
                        }
                      }}
                    >


                      <div className="batch-history-main">

                        <div>

                          <strong>
                            {historyBatch.name}
                          </strong>

                          <span className="batch-history-id">
                            {historyBatch.id}
                          </span>

                        </div>


                        <span
                          className={
                            `batch-history-status ${
                              historyBatch.status
                            }`
                          }
                        >

                          {historyBatch.status}

                        </span>

                      </div>


                      {/* Metrics */}

                      <div className="batch-history-metrics">


                        <div>

                          <span>
                            Evaluated
                          </span>

                          <strong>
                            {
                              historyBatch.transactions_evaluated ??
                              0
                            }
                          </strong>

                        </div>


                        <div>

                          <span>
                            Revenue at risk
                          </span>

                          <strong>
                            {formatCurrency(
                              historyBatch.revenue_at_risk
                            )}
                          </strong>

                        </div>


                        <div>

                          <span>
                            Recovered
                          </span>

                          <strong>
                            {historyBatch.recovered ?? 0}
                          </strong>

                        </div>


                        <div>

                          <span>
                            Revenue recovered
                          </span>

                          <strong>
                            {formatCurrency(
                              historyBatch.revenue_recovered
                            )}
                          </strong>

                        </div>


                        <div>

                          <span>
                            Recovery rate
                          </span>

                          <strong>
                            {
                              historyBatch.recovery_rate ??
                              0
                            }%
                          </strong>

                        </div>


                      </div>


                      {/* Action distribution */}

                      <div className="batch-history-actions">


                        <span>

                          Auto retry{" "}

                          <strong>
                            {historyBatch.auto_retry || 0}
                          </strong>

                        </span>


                        <span>

                          Customer action{" "}

                          <strong>
                            {historyBatch.customer_action || 0}
                          </strong>

                        </span>


                        <span>

                          Escalated{" "}

                          <strong>
                            {historyBatch.escalated || 0}
                          </strong>

                        </span>


                        <span>

                          Stopped{" "}

                          <strong>
                            {historyBatch.stopped || 0}
                          </strong>

                        </span>


                      </div>


                      {/* Date */}

                      <div className="batch-history-date">

                        Created{" "}

                        {historyBatch.created_at
                          ? new Date(
                              historyBatch.created_at
                            ).toLocaleString(
                              "en-IN",
                              {
                                dateStyle:
                                  "medium",
                                timeStyle:
                                  "short",
                              }
                            )
                          : "—"}

                      </div>


                    </div>

                  )
                )}

              </div>

            </>

          )}

        </section>


        {/* =====================================================
            RECENT FAILED PAYMENTS
        ===================================================== */}

        <section className="panel transactions-panel">

          <div className="panel-header">

            <div>

              <h3>
                Recent failed payments
              </h3>

              <p>
                Transactions currently being evaluated
                for recovery
              </p>

            </div>


            <button
              className="text-button"
              onClick={() => navigate("/transactions")}
            >

              View all

              <span>
                →
              </span>

            </button>

          </div>


          <div className="table-wrapper">

            <table>

              <thead>

                <tr>

                  <th>
                    Transaction
                  </th>

                  <th>
                    Customer
                  </th>

                  <th>
                    Amount
                  </th>

                  <th>
                    Failure
                  </th>

                  <th>
                    AI Risk
                  </th>

                  <th>
                    Recovery decision
                  </th>

                </tr>

              </thead>


              <tbody>

                {transactions.length === 0 ? (

                  <tr>

                    <td colSpan="6">
                      No failed payments found.
                    </td>

                  </tr>

                ) : (

                  transactions.map(
                    (transaction) => {

                      const risk =
                        transaction.risk;

                      const recovery =
                        transaction.recovery;

                      const riskLevel =
                        getRiskLevel(risk);

                      const riskScore =
                        getRiskScore(risk);

                      const recoveryProbability =
                        getRecoveryProbability(
                          risk
                        );


                      return (

                        <tr
                          key={transaction.id}
                          className="dashboard-transaction-row"
                          onClick={() =>
                            navigate(
                              `/transactions/${transaction.id}`
                            )
                          }
                        >


                          {/* Transaction */}

                          <td>

                            <span className="transaction-id">

                              {transaction.id}

                            </span>

                          </td>


                          {/* Customer */}

                          <td>

                            <div>

                              <strong>

                                {
                                  transaction.customer
                                    ?.name ||
                                  "Unknown customer"
                                }

                              </strong>

                              <div>

                                {
                                  transaction.customer
                                    ?.email ||
                                  ""
                                }

                              </div>

                            </div>

                          </td>


                          {/* Amount */}

                          <td className="amount">

                            {formatCurrency(
                              transaction.amount
                            )}

                          </td>


                          {/* Failure */}

                          <td className="reason">

                            {
                              transaction.failure_reason ||
                              "Unknown"
                            }

                          </td>


                          {/* AI RISK */}

                          <td>

                            <div className="ai-risk-cell">

                              <div className="ai-risk-top">

                                <span
                                  className={
                                    `risk-badge ${
                                      riskLevel.toLowerCase()
                                    }`
                                  }
                                >

                                  {riskLevel}

                                </span>


                                {riskScore !== null && (

                                  <strong>

                                    {riskScore}/100

                                  </strong>

                                )}

                              </div>


                              {recoveryProbability !== null && (

                                <span className="ai-probability">

                                  {
                                    recoveryProbability.toFixed(
                                      1
                                    )
                                  }%

                                  {" "}
                                  recovery probability

                                </span>

                              )}

                            </div>

                          </td>


                          {/* RECOVERY DECISION */}

                          <td>

                            <div className="recovery-decision-cell">

                              {recovery ? (

                                <>

                                  <strong
                                    className={
                                      `decision-text ${
                                        getDecisionClass(
                                          recovery.decision
                                        )
                                      }`
                                    }
                                  >

                                    {
                                      getDecisionLabel(
                                        recovery.decision
                                      )
                                    }

                                  </strong>


                                  <span className="recovery-status">

                                    <span className="status-indicator"></span>

                                    {
                                      getRecoveryStatus(
                                        recovery
                                      )
                                    }

                                  </span>

                                </>

                              ) : (

                                <span className="muted">

                                  No decision

                                </span>

                              )}

                            </div>

                          </td>


                        </tr>

                      );

                    }
                  )

                )}

              </tbody>

            </table>

          </div>

        </section>


      </section>

    </>

  );

}


export default Dashboard;