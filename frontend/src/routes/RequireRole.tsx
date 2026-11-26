import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { LoadingState } from "../components/common/States";
import { useAuth } from "../hooks/useAuth";
import type { Role } from "../types/api";

/** Route guard. The backend enforces permissions too - this only keeps the UI honest. */
export function RequireRole({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <LoadingState label="Checking session…" />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (roles && !roles.includes(user.role)) {
    return <p role="alert" className="card text-sm">Your account ({user.role}) does not have access to this page.</p>;
  }
  return <>{children}</>;
}
