import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "../hooks/useAuth";
import { Card } from "./ui/Card";
import { EmptyState } from "./ui/Feedback";

export function AdminRoute() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-brand-700 border-t-transparent" />
      </div>
    );
  }

  if (!user) return <Navigate to="/login" replace />;

  if (user.role !== "admin") {
    return (
      <Card>
        <EmptyState
          title="Accès refusé"
          description="Le backoffice est réservé aux administrateurs."
        />
      </Card>
    );
  }

  return <Outlet />;
}
