import { Navigate, Outlet, useLocation } from "react-router-dom";

import type { UserRole } from "../api/client";
import { useAuth } from "../auth/auth-context";

export function ProtectedRoute({ requiredRole }: { requiredRole?: UserRole }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return <div className="panel loading-state">Loading your account…</div>;
  }
  if (!user) {
    return <Navigate to="/" replace state={{ from: location.pathname }} />;
  }
  if (requiredRole && user.role !== requiredRole) {
    return <Navigate to="/dashboard" replace />;
  }
  return <Outlet />;
}
