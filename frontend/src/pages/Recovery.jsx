import { useEffect, useState } from "react";
import Topbar from "../components/Topbar";

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000";

const LIMIT = 50;

// =========================================================
// HELPERS
// =========================================================

function formatDecision(decision) {
  switch (decision) {
    case "RETRY_PAYMENT":
      return "Retry payment";

    case "REQUEST_CUSTOMER_ACTION":
    case "CUSTOMER_ACTION":
      return "Customer action";

    case "ESCALATE":
      return "Escalated";

    case "STOP_RETRIES":
    case "STOP":
    case "DO_NOT_RETRY":
      return "Stopped";

    default:
      return decision || "Unknown";
  }
}

function formatStatus(status) {
  switch (status) {
    case "pending":
      return "Pending";

    case "processing":
      return "Processing";

    case "waiting_for_payment":
      return "Waiting for payment";

    case "completed":
      return "Completed";

    case "failed":
      return "Failed";

    default:
      return status || "Unknown";
  }
}

function getStatusClass(status) {
  switch (status) {
    case "completed":
      return "positive";

    case "failed":
      return "negative";

    case "processing":
    case "waiting_for_payment":
      return "warning";

    default:
      return "neutral";
  }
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

function formatCurrency(value) {
  if (
    value === null ||
    value === undefined ||
    Number.isNaN(Number(value))
  ) {
    return "₹0";
  }

  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value));
}

// =========================================================
// COMPONENT
// =========================================================

function Recovery() {
  const [decisions, setDecisions] = useState([]);

  const [dashboard, setDashboard] = useState(null);

  const [page, setPage] = useState(1);

  const [pagination, setPagination] = useState({
    page: 1,
    limit: LIMIT,
    total: 0,
    pages: 0,
  });

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  // =======================================================
  // LOAD RECOVERY DATA
  // =======================================================

  async function loadRecoveries(requestedPage = page) {
    try {
      setLoading(true);
      setError("");

      const decisionsUrl =
        `${API_BASE}/api/v1/recovery/decisions` +
        `?page=${requestedPage}&limit=${LIMIT}`;

      const dashboardUrl =
        `${API_BASE}/api/v1/recovery/dashboard`;

      const [
        decisionsResponse,
        dashboardResponse,
      ] = await Promise.all([
        fetch(decisionsUrl),
        fetch(dashboardUrl),
      ]);

      if (!decisionsResponse.ok) {
        throw new Error(
          `Failed to load recovery decisions (${decisionsResponse.status})`
        );
      }

      if (!dashboardResponse.ok) {
        throw new Error(
          `Failed to load recovery dashboard (${dashboardResponse.status})`
        );
      }

      const decisionsData =
        await decisionsResponse.json();

      const dashboardData =
        await dashboardResponse.json();

      // ---------------------------------------------------
      // Decisions
      // ---------------------------------------------------

      setDecisions(
        Array.isArray(decisionsData.items)
          ? decisionsData.items
          : []
      );

      setPagination(
        decisionsData.pagination || {
          page: requestedPage,
          limit: LIMIT,
          total: 0,
          pages: 0,
        }
      );

      // ---------------------------------------------------
      // Dashboard metrics
      // ---------------------------------------------------

      setDashboard(dashboardData);
    } catch (err) {
      console.error(
        "Recovery loading error:",
        err
      );

      setError(
        err?.message ||
          "Unable to load recovery data."
      );

      setDecisions([]);
      setDashboard(null);
    } finally {
      setLoading(false);
    }
  }

  // =======================================================
  // INITIAL LOAD + PAGE CHANGE
  // =======================================================

  useEffect(() => {
    loadRecoveries(page);
  }, [page]);

  // =======================================================
  // METRICS
  // =======================================================

  const activeRecoveries =
    dashboard?.pending_recovery ?? 0;

  const totalDecisions =
    dashboard?.total_decisions ??
    pagination.total ??
    0;

  const completedRecoveries =
    dashboard?.recoveries ?? 0;

  /*
   * Current backend dashboard returns retry_payment
   * as the total RETRY_PAYMENT decisions.
   *
   * For the "Checkout created" card we calculate it
   * from the loaded decisions only when possible.
   *
   * This represents:
   * RETRY_PAYMENT + waiting_for_payment
   */
  const checkoutCreated =
    dashboard?.checkout_created ?? 0;

  // =======================================================
  // PAGINATION DISPLAY
  // =======================================================

  const currentPage =
    pagination.page || page;

  const currentLimit =
    pagination.limit || LIMIT;

  const firstItem =
    pagination.total === 0
      ? 0
      : (currentPage - 1) * currentLimit + 1;

  const lastItem =
    pagination.total === 0
      ? 0
      : Math.min(
          currentPage * currentLimit,
          pagination.total
        );

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <>
      <Topbar
        title="Recovery"
        breadcrumb="Recovery"
      />

      <section className="content">

        {/* =================================================
            HEADER
        ================================================= */}

        <div className="welcome-row">
          <div>
            <h2>
              Recovery operations
            </h2>

            <p>
              Track automated payment recovery
              decisions and execution.
            </p>
          </div>

          <button
            className="secondary-button"
            onClick={() =>
              loadRecoveries(page)
            }
            disabled={loading}
          >
            {loading
              ? "Refreshing..."
              : "Refresh"}
          </button>
        </div>

        {/* =================================================
            STATS
        ================================================= */}

        <section className="stats-grid">

          {/* ACTIVE */}
          <div className="stat-card">
            <div className="stat-label">
              Active recoveries
            </div>

            <div className="stat-value">
              {loading && !dashboard
                ? "—"
                : activeRecoveries}
            </div>

            <div className="stat-meta neutral">
              Pending execution
            </div>
          </div>

          {/* CHECKOUT */}
          <div className="stat-card">
            <div className="stat-label">
              Checkout created
            </div>

            <div className="stat-value">
              {loading && !dashboard
                ? "—"
                : checkoutCreated}
            </div>

            <div className="stat-meta positive">
              Awaiting payment
            </div>
          </div>

          {/* COMPLETED */}
          <div className="stat-card">
            <div className="stat-label">
              Completed
            </div>

            <div className="stat-value">
              {loading && !dashboard
                ? "—"
                : completedRecoveries}
            </div>

            <div className="stat-meta positive">
              Successfully recovered
            </div>
          </div>

          {/* TOTAL DECISIONS */}
          <div className="stat-card">
            <div className="stat-label">
              Total decisions
            </div>

            <div className="stat-value">
              {loading && !dashboard
                ? "—"
                : totalDecisions}
            </div>

            <div className="stat-meta neutral">
              Recovery engine decisions
            </div>
          </div>

        </section>

        {/* =================================================
            ADDITIONAL RECOVERY SUMMARY
        ================================================= */}

        {dashboard && (
          <section className="stats-grid">

            <div className="stat-card">
              <div className="stat-label">
                Recovery rate
              </div>

              <div className="stat-value">
                {Number(
                  dashboard.recovery_rate ?? 0
                ).toFixed(1)}
                %
              </div>

              <div className="stat-meta positive">
                Completed recovery rate
              </div>
            </div>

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
                Currently failed payments
              </div>
            </div>

            <div className="stat-card">
              <div className="stat-label">
                Expected recovery
              </div>

              <div className="stat-value">
                {formatCurrency(
                  dashboard.expected_recovery
                )}
              </div>

              <div className="stat-meta positive">
                AI estimated value
              </div>
            </div>

            <div className="stat-card">
              <div className="stat-label">
                Failed recoveries
              </div>

              <div className="stat-value">
                {dashboard.failed_recoveries ?? 0}
              </div>

              <div className="stat-meta neutral">
                Recovery execution failures
              </div>
            </div>

          </section>
        )}

        {/* =================================================
            ERROR
        ================================================= */}

        {error && (
          <div className="panel">
            <div className="panel-header">
              <div>
                <h3>
                  Unable to load recovery data
                </h3>

                <p>
                  {error}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* =================================================
            RECOVERY DECISIONS
        ================================================= */}

        <div className="panel transactions-panel">

          <div className="panel-header">

            <div>
              <h3>
                Recovery decisions
              </h3>

              <p>
                Decisions generated by the
                recovery engine
              </p>
            </div>

            {!loading &&
              pagination.total > 0 && (
                <div className="stat-meta neutral">
                  Showing{" "}
                  {firstItem}
                  {"–"}
                  {lastItem}
                  {" "}of{" "}
                  {pagination.total}
                </div>
              )}

          </div>

          {/* =================================================
              TABLE
          ================================================= */}

          <div className="table-wrapper">

            <table>

              <thead>
                <tr>
                  <th>
                    Decision
                  </th>

                  <th>
                    Transaction
                  </th>

                  <th>
                    Priority
                  </th>

                  <th>
                    Status
                  </th>

                  <th>
                    Schedule
                  </th>

                  <th>
                    Created
                  </th>
                </tr>
              </thead>

              <tbody>

                {/* LOADING */}
                {loading ? (
                  <tr>
                    <td
                      colSpan="6"
                      className="empty-state"
                    >
                      Loading recovery
                      decisions...
                    </td>
                  </tr>

                ) : decisions.length === 0 ? (

                  /* EMPTY */
                  <tr>
                    <td
                      colSpan="6"
                      className="empty-state"
                    >
                      No recovery
                      decisions found.
                    </td>
                  </tr>

                ) : (

                  /* DATA */
                  decisions.map((item) => (
                    <tr
                      key={item.id}
                    >

                      {/* DECISION */}
                      <td>
                        <span className="transaction-id">
                          {formatDecision(
                            item.decision
                          )}
                        </span>
                      </td>

                      {/* TRANSACTION */}
                      <td>
                        <span className="transaction-id">
                          {item.transaction_id}
                        </span>
                      </td>

                      {/* PRIORITY */}
                      <td className="amount">
                        {item.priority ??
                          "—"}
                      </td>

                      {/* STATUS */}
                      <td>
                        <span
                          className={
                            `recovery-status ` +
                            getStatusClass(
                              item.status
                            )
                          }
                        >
                          <span className="status-indicator"></span>

                          {formatStatus(
                            item.status
                          )}
                        </span>
                      </td>

                      {/* SCHEDULE */}
                      <td className="reason">
                        {item.scheduled_at
                          ? formatDate(
                              item.scheduled_at
                            )
                          : "—"}
                      </td>

                      {/* CREATED */}
                      <td className="reason">
                        {formatDate(
                          item.created_at
                        )}
                      </td>

                    </tr>
                  ))

                )}

              </tbody>

            </table>

          </div>

          {/* =================================================
              PAGINATION
          ================================================= */}

          {!loading &&
            pagination.pages > 1 && (

              <div
                className="pagination-bar"
                style={{
                  display: "flex",
                  justifyContent:
                    "space-between",
                  alignItems: "center",
                  padding: "18px 20px",
                  borderTop:
                    "1px solid rgba(255,255,255,0.08)",
                }}
              >

                <div className="stat-meta neutral">
                  Page{" "}
                  {currentPage}
                  {" "}of{" "}
                  {pagination.pages}
                </div>

                <div
                  style={{
                    display: "flex",
                    gap: "8px",
                  }}
                >

                  <button
                    className="secondary-button"
                    disabled={
                      currentPage <= 1 ||
                      loading
                    }
                    onClick={() =>
                      setPage(
                        (current) =>
                          current - 1
                      )
                    }
                  >
                    ← Previous
                  </button>

                  <button
                    className="secondary-button"
                    disabled={
                      currentPage >=
                        pagination.pages ||
                      loading
                    }
                    onClick={() =>
                      setPage(
                        (current) =>
                          current + 1
                      )
                    }
                  >
                    Next →
                  </button>

                </div>

              </div>

            )}

        </div>

      </section>
    </>
  );
}

export default Recovery;