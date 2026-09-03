import { BrowserRouter, Routes, Route } from "react-router-dom";

import Sidebar from "./components/Sidebar";

import Dashboard from "./pages/Dashboard";
import Transactions from "./pages/Transactions";
import TransactionDetails from "./pages/TransactionDetails";
import Recovery from "./pages/Recovery";
import Activity from "./pages/Activity";
import BatchDetails from "./pages/BatchDetails";

import "./App.css";


function App() {

  return (

    <BrowserRouter>

      <div className="app-shell">

        <Sidebar />

        <main className="main-content">

          <Routes>

            {/* =================================================
                DASHBOARD
            ================================================= */}

            <Route
              path="/"
              element={<Dashboard />}
            />


            {/* =================================================
                TRANSACTIONS
            ================================================= */}

            <Route
              path="/transactions"
              element={<Transactions />}
            />

            <Route
              path="/transactions/:transactionId"
              element={<TransactionDetails />}
            />


            {/* =================================================
                RECOVERY
            ================================================= */}

            <Route
              path="/recovery"
              element={<Recovery />}
            />


            {/* =================================================
                BATCH RECOVERY DETAILS
            ================================================= */}

            <Route
              path="/recovery/batches/:batchId"
              element={<BatchDetails />}
            />


            {/* =================================================
                ACTIVITY
            ================================================= */}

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