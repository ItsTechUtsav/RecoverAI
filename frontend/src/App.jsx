import { BrowserRouter, Routes, Route } from "react-router-dom";

import Sidebar from "./components/Sidebar";
import Dashboard from "./pages/Dashboard";
import Transactions from "./pages/Transactions";
import TransactionDetails from "./pages/TransactionDetails";
import Recovery from "./pages/Recovery";
import Activity from "./pages/Activity";

import "./App.css";

function App() {
  return (
    <BrowserRouter>
      <div className="app-shell">
        <Sidebar />

        <main className="main-content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route
              path="/transactions"
              element={<Transactions />}
            />

            <Route
              path="/transactions/:transactionId"
              element={<TransactionDetails />}
            />
            <Route
              path="/recovery"
              element={<Recovery />}
            />
            <Route
              path="/activity"
              element={<Activity />}
            />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;