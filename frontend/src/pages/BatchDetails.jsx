import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import Topbar from "../components/Topbar";

import {
  getRecoveryBatch,
} from "../services/api";


function BatchDetails() {

  const {
    batchId,
  } = useParams();

  const navigate =
    useNavigate();


  const [data, setData] =
    useState(null);

  const [loading, setLoading] =
    useState(true);

  const [error, setError] =
    useState("");


  useEffect(() => {

    async function loadBatch() {

      try {

        setLoading(true);
        setError("");

        const result =
          await getRecoveryBatch(
            batchId
          );

        setData(result);

      } catch (err) {

        setError(
          err.message ||
          "Failed to load batch."
        );

      } finally {

        setLoading(false);

      }

    }

    loadBatch();

  }, [batchId]);


  const formatCurrency = (
    amount
  ) => {

    return new Intl.NumberFormat(
      "en-IN",
      {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 0,
      }
    ).format(amount || 0);

  };


  const formatDate = (
    value
  ) => {

    if (!value) {
      return "—";
    }

    return new Date(
      value
    ).toLocaleString(
      "en-IN",
      {
        dateStyle: "medium",
        timeStyle: "short",
      }
    );

  };


  const getActionLabel = (
    action
  ) => {

    const labels = {

      retry:
        "Auto retry",

      customer_action:
        "Customer action",

      escalated:
        "Escalated",

      stopped:
        "Stopped",

    };

    return (
      labels[action] ||
      action ||
      "Unknown"
    );

  };


  const getOutcomeLabel = (
    outcome
  ) => {

    const labels = {

      recovered:
        "Recovered",

      recovery_failed:
        "Recovery failed",

      customer_action_required:
        "Customer action required",

      manual_review:
        "Manual review",

      stopped:
        "Stopped",

    };

    return (
      labels[outcome] ||
      outcome ||
      "Pending"
    );

  };


  const getRiskClass = (
    level
  ) => {

    if (!level) {
      return "";
    }

    return level
      .toLowerCase();

  };


  if (loading) {

    return (

      <>

        <Topbar
          title="Batch details"
          breadcrumb="Recovery / Batch"
        />

        <section className="content">

          <div className="panel">

            <h3>
              Loading batch...
            </h3>

            <p>
              Fetching batch recovery details.
            </p>

          </div>

        </section>

      </>

    );

  }


  if (error) {

    return (

      <>

        <Topbar
          title="Batch details"
          breadcrumb="Recovery / Batch"
        />

        <section className="content">

          <div className="panel">

            <h3>
              Unable to load batch
            </h3>

            <p>
              {error}
            </p>

            <button
              className="primary-button"
              onClick={() =>
                navigate("/")
              }
            >
              Back to Dashboard
            </button>

          </div>

        </section>

      </>

    );

  }


  if (!data) {
    return null;
  }


  const batch =
    data.batch;

  const transactions =
    data.transactions || [];


  return (

    <>

      <Topbar
        title="Batch details"
        breadcrumb="Recovery / Batch"
      />


      <section className="content">


        {/* =====================================================
            BACK
        ===================================================== */}

        <button
          className="text-button"
          onClick={() =>
            navigate("/")
          }
        >

          ← Back to Dashboard

        </button>


        {/* =====================================================
            HEADER
        ===================================================== */}

        <div className="batch-details-header">

          <div>

            <span className="section-eyebrow">
              BATCH RECOVERY
            </span>

            <h1>
              {batch.name}
            </h1>

            <p>
              Batch ID: {batch.id}
            </p>

          </div>


          <span
            className={
              `batch-history-status ${
                batch.status
              }`
            }
          >
            {batch.status}
          </span>

        </div>


        {/* =====================================================
            METRICS
        ===================================================== */}

        <section className="batch-details-stats">


          <div className="batch-detail-stat">

            <span>
              Transactions evaluated
            </span>

            <strong>
              {batch.transactions_evaluated}
            </strong>

          </div>


          <div className="batch-detail-stat">

            <span>
              Revenue at risk
            </span>

            <strong>
              {formatCurrency(
                batch.revenue_at_risk
              )}
            </strong>

          </div>


          <div className="batch-detail-stat">

            <span>
              Recovered
            </span>

            <strong>
              {batch.recovered}
            </strong>

          </div>


          <div className="batch-detail-stat">

            <span>
              Revenue recovered
            </span>

            <strong>
              {formatCurrency(
                batch.revenue_recovered
              )}
            </strong>

          </div>


          <div className="batch-detail-stat">

            <span>
              Recovery rate
            </span>

            <strong>
              {batch.recovery_rate}%
            </strong>

          </div>


        </section>


        {/* =====================================================
            DECISION DISTRIBUTION
        ===================================================== */}

        <section className="panel">

          <div className="panel-header">

            <div>

              <h3>
                Recovery decisions
              </h3>

              <p>
                How AI decisions were distributed
                across this batch.
              </p>

            </div>

          </div>


          <div className="batch-detail-actions">


            <div>

              <span>
                Auto retry
              </span>

              <strong>
                {batch.auto_retry}
              </strong>

            </div>


            <div>

              <span>
                Customer action
              </span>

              <strong>
                {batch.customer_action}
              </strong>

            </div>


            <div>

              <span>
                Escalated
              </span>

              <strong>
                {batch.escalated}
              </strong>

            </div>


            <div>

              <span>
                Stopped
              </span>

              <strong>
                {batch.stopped}
              </strong>

            </div>


          </div>

        </section>


        {/* =====================================================
            BATCH INFORMATION
        ===================================================== */}

        <section className="panel">

          <div className="panel-header">

            <div>

              <h3>
                Batch information
              </h3>

              <p>
                Execution and simulation details.
              </p>

            </div>

          </div>


          <div className="batch-info-grid">


            <div>

              <span>
                Status
              </span>

              <strong>
                {batch.status}
              </strong>

            </div>


            <div>

              <span>
                Created
              </span>

              <strong>
                {formatDate(
                  batch.created_at
                )}
              </strong>

            </div>


            <div>

              <span>
                Completed
              </span>

              <strong>
                {formatDate(
                  batch.completed_at
                )}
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


          </div>


          <div className="batch-simulation-note">

            Simulation based on AI recovery probability.
            No live payment was executed.

          </div>

        </section>


        {/* =====================================================
            TRANSACTIONS
        ===================================================== */}

        <section className="panel">

          <div className="panel-header">

            <div>

              <h3>
                Batch transactions
              </h3>

              <p>
                {transactions.length} transactions
                evaluated in this batch.
              </p>

            </div>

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
                    Action
                  </th>

                  <th>
                    Outcome
                  </th>

                </tr>

              </thead>


              <tbody>

                {transactions.length === 0 ? (

                  <tr>

                    <td colSpan="7">
                      No transactions found.
                    </td>

                  </tr>

                ) : (

                  transactions.map(
                    (item) => {

                      const risk =
                        item.risk;

                      const customer =
                        item.customer;


                      return (

                        <tr
                          key={item.id}
                          className="batch-transaction-row"
                          onClick={() =>
                            navigate(
                              `/transactions/${item.transaction_id}`
                            )
                          }
                        >


                          {/* Transaction */}

                          <td>

                            <span className="transaction-id">

                              {
                                item.transaction_id
                              }

                            </span>

                          </td>


                          {/* Customer */}

                          <td>

                            <strong>

                              {
                                customer?.name ||
                                "Unknown"
                              }

                            </strong>

                            <div className="table-subtext">

                              {
                                customer?.email ||
                                ""
                              }

                            </div>

                          </td>


                          {/* Amount */}

                          <td className="amount">

                            {formatCurrency(
                              item.amount
                            )}

                          </td>


                          {/* Failure */}

                          <td>

                            {
                              item.failure_reason ||
                              "—"
                            }

                          </td>


                          {/* Risk */}

                          <td>

                            {risk ? (

                              <div className="batch-risk-cell">

                                <span
                                  className={
                                    `risk-badge ${
                                      getRiskClass(
                                        risk.risk_level
                                      )
                                    }`
                                  }
                                >

                                  {
                                    risk.risk_level
                                  }

                                </span>

                                <strong>

                                  {
                                    risk.risk_score
                                  }/100

                                </strong>

                              </div>

                            ) : (

                              "—"

                            )}

                          </td>


                          {/* Action */}

                          <td>

                            <span
                              className={
                                `batch-action-label ${
                                  item.action
                                }`
                              }
                            >

                              {
                                getActionLabel(
                                  item.action
                                )
                              }

                            </span>

                          </td>


                          {/* Outcome */}

                          <td>

                            <span
                              className={
                                `batch-outcome ${
                                  item.outcome
                                }`
                              }
                            >

                              {
                                getOutcomeLabel(
                                  item.outcome
                                )
                              }

                            </span>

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


export default BatchDetails;