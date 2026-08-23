import Topbar from "../components/Topbar";

const events = [
  {
    time: "16:40",
    type: "Recovery completed",
    description:
      "Payment captured successfully after recovery checkout.",
    source: "razorpay-webhook",
  },
  {
    time: "16:38",
    type: "Checkout created",
    description:
      "Recovery order created for retry payment.",
    source: "recovery-worker",
  },
  {
    time: "16:37",
    type: "Recovery decision",
    description:
      "High-confidence retry decision created.",
    source: "recovery-decision-service",
  },
  {
    time: "16:35",
    type: "Payment failed",
    description:
      "Transaction failed because of a temporary bank timeout.",
    source: "razorpay-webhook",
  },
];

function Activity() {
  return (
    <>
      <Topbar
        title="Activity"
        breadcrumb="Activity"
      />

      <section className="content">
        <div className="welcome-row">
          <div>
            <h2>System activity</h2>
            <p>
              Audit trail of payment and recovery events.
            </p>
          </div>
        </div>

        <div className="panel activity-panel">
          <div className="panel-header">
            <div>
              <h3>Recent events</h3>
              <p>
                Recovery workflow activity
              </p>
            </div>
          </div>

          <div className="activity-list">
            {events.map((event, index) => (
              <div
                className="activity-item"
                key={`${event.time}-${index}`}
              >
                <div className="activity-time">
                  {event.time}
                </div>

                <div className="activity-marker">
                  <span></span>
                </div>

                <div className="activity-content">
                  <div className="activity-title">
                    {event.type}
                  </div>

                  <div className="activity-description">
                    {event.description}
                  </div>

                  <div className="activity-source">
                    {event.source}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}

export default Activity;