import { NavLink } from "react-router-dom";

function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">R</div>

        <div>
          <div className="brand-name">RecoverAI</div>
          <div className="brand-subtitle">Revenue Recovery</div>
        </div>
      </div>

      <nav className="navigation">
        <div className="nav-section-title">WORKSPACE</div>

        <NavLink
          to="/"
          end
          className={({ isActive }) =>
            `nav-item ${isActive ? "active" : ""}`
          }
        >
          <span className="nav-icon">⌂</span>
          Dashboard
        </NavLink>

        <NavLink
          to="/transactions"
          className={({ isActive }) =>
            `nav-item ${isActive ? "active" : ""}`
          }
        >
          <span className="nav-icon">▤</span>
          Transactions
        </NavLink>

        <NavLink
          to="/recovery"
          className={({ isActive }) =>
            `nav-item ${isActive ? "active" : ""}`
          }
        >
          <span className="nav-icon">↻</span>
          Recovery
        </NavLink>

        <NavLink
          to="/activity"
          className={({ isActive }) =>
            `nav-item ${isActive ? "active" : ""}`
          }
        >
          <span className="nav-icon">◷</span>
          Activity
        </NavLink>
      </nav>

      <div className="sidebar-bottom">
        <div className="system-status">
          <span className="status-dot"></span>

          <div>
            <div className="system-title">
              System operational
            </div>

            <div className="system-subtitle">
              Recovery worker active
            </div>
          </div>
        </div>

        <div className="sidebar-version">
          RecoverAI v0.1
        </div>
      </div>
    </aside>
  );
}

export default Sidebar;