import { Navigate, Route, Routes } from "react-router-dom";

import { AppShell } from "./components/AppShell";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { publicRegistrationEnabled } from "./config";
import { AgentDashboardPage } from "./pages/AgentDashboardPage";
import { CreateTicketPage } from "./pages/CreateTicketPage";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { TicketDetailPage } from "./pages/TicketDetailPage";

function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<LoginPage />} />
        <Route
          path="register"
          element={publicRegistrationEnabled ? <RegisterPage /> : <Navigate to="/" replace />}
        />
        <Route element={<ProtectedRoute />}>
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="tickets/new" element={<CreateTicketPage />} />
          <Route path="tickets/:ticketId" element={<TicketDetailPage />} />
        </Route>
        <Route element={<ProtectedRoute requiredRole="administrator" />}>
          <Route path="admin" element={<AgentDashboardPage />} />
          <Route path="admin/tickets/:ticketId" element={<TicketDetailPage adminView />} />
          <Route path="agent" element={<Navigate to="/admin" replace />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export default App;
