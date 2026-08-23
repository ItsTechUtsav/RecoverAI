import Topbar from "../components/Topbar";

const transactions = [
  {
    id: "TXN-8F42A",
    customer: "Rahul Mehta",
    amount: "₹4,999",
    reason: "Temporary bank timeout",
    risk: "High",
    recovery: "Retry scheduled",
  },
  {
    id: "TXN-19BC7",
    customer: "Ananya Singh",
    amount: "₹1,850",
    reason: "Gateway timeout",
    risk: "High",
    recovery: "Checkout created",
  },
  {
    id: "TXN-52DA1",
    customer: "Vikram Rao",
    amount: "₹2,400",
    reason: "Insufficient funds",
    risk: "Medium",
    recovery: "Customer action",
  },
  {
    id: "TXN-73CE9",
    customer: "Priya Shah",
    amount: "₹7,200",
    reason: "Temporary bank error",
    risk: "High",
    recovery: "Recovered",
  },
];

function Dashboard() {
  return (
    <>
      <Topbar
        title="Recovery overview"
        breadcrumb="Overview"
      />

      <section className="content">
        <div className="welcome-row">
          <div>
            <h2>Good evening, Utsav</h2>
            <p>
              Monitor failed payments and track revenue recovery.
            </p>
          </div>

          <button className="date-button">
            Last 30 days
            <span>⌄</span>
          </button>
        </div>

        <section className="stats-grid">
          <div className="stat-card">
            <div className="stat-label">Revenue at risk</div>
            <div className="stat-value">₹24,850</div>
            <div className="stat-meta positive">
              ↑ 12.4% <span>vs previous period</span>
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-label">Recoveries</div>
            <div className="stat-value">18</div>
            <div className="stat-meta positive">
              ↑ 4 <span>this period</span>
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-label">Recovery rate</div>
            <div className="stat-value">72.4%</div>
            <div className="stat-meta positive">
              ↑ 6.8% <span>vs previous period</span>
            </div>
          </div>

          <div className="stat-card">
            <div className="stat-label">Pending recovery</div>
            <div className="stat-value">7</div>
            <div className="stat-meta neutral">
              3 scheduled <span>4 awaiting action</span>
            </div>
          </div>
        </section>

        <section className="dashboard-grid">
          <div className="panel recovery-panel">
            <div className="panel-header">
              <div>
                <h3>Recovery performance</h3>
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

          <div className="panel decision-panel">
            <div className="panel-header">
              <div>
                <h3>Recovery decisions</h3>
                <p>
                  Current decision distribution
                </p>
              </div>
            </div>

            <div className="decision-list">
              <div className="decision-row">
                <div className="decision-info">
                  <span className="decision-marker retry"></span>
                  <span>Retry payment</span>
                </div>
                <strong>12</strong>
              </div>

              <div className="decision-row">
                <div className="decision-info">
                  <span className="decision-marker action"></span>
                  <span>Customer action</span>
                </div>
                <strong>4</strong>
              </div>

              <div className="decision-row">
                <div className="decision-info">
                  <span className="decision-marker escalate"></span>
                  <span>Escalated</span>
                </div>
                <strong>3</strong>
              </div>

              <div className="decision-row">
                <div className="decision-info">
                  <span className="decision-marker stopped"></span>
                  <span>Stopped</span>
                </div>
                <strong>2</strong>
              </div>
            </div>

            <div className="decision-total">
              <span>Total decisions</span>
              <strong>21</strong>
            </div>
          </div>
        </section>

        <section className="panel transactions-panel">
          <div className="panel-header">
            <div>
              <h3>Recent failed payments</h3>
              <p>
                Transactions currently being evaluated
                for recovery
              </p>
            </div>

            <button className="text-button">
              View all
              <span>→</span>
            </button>
          </div>

          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Transaction</th>
                  <th>Customer</th>
                  <th>Amount</th>
                  <th>Failure reason</th>
                  <th>Risk</th>
                  <th>Recovery status</th>
                </tr>
              </thead>

              <tbody>
                {transactions.map((transaction) => (
                  <tr key={transaction.id}>
                    <td>
                      <span className="transaction-id">
                        {transaction.id}
                      </span>
                    </td>

                    <td>{transaction.customer}</td>

                    <td className="amount">
                      {transaction.amount}
                    </td>

                    <td className="reason">
                      {transaction.reason}
                    </td>

                    <td>
                      <span
                        className={`risk-badge ${transaction.risk.toLowerCase()}`}
                      >
                        {transaction.risk}
                      </span>
                    </td>

                    <td>
                      <span className="recovery-status">
                        <span className="status-indicator"></span>
                        {transaction.recovery}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </section>
    </>
  );
}

export default Dashboard;