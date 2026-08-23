function Topbar({ title, breadcrumb }) {
  return (
    <header className="topbar">
      <div>
        <div className="breadcrumb">
          Workspace / {breadcrumb}
        </div>

        <h1>{title}</h1>
      </div>

      <div className="topbar-right">
        <div className="environment">
          <span className="environment-dot"></span>
          Test environment
        </div>

        <div className="avatar">US</div>
      </div>
    </header>
  );
}

export default Topbar;