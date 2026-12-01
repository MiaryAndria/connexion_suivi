import { Navigate, Route, Routes } from "react-router-dom";

import { AdminRoute } from "../components/AdminRoute";
import { AppLayout } from "../components/layout/AppLayout";
import { ProtectedRoute } from "../components/ProtectedRoute";
import { Backoffice } from "../pages/Backoffice";
import { FilialeEquipments } from "../pages/FilialeEquipments";
import { Login } from "../pages/Login";
import { Register } from "../pages/Register";
import { TopConsumers } from "../pages/TopConsumers";
import { TopUrls } from "../pages/TopUrls";
import { TrafficDashboard } from "../pages/TrafficDashboard";
import { UserEdit } from "../pages/UserEdit";
import { Users } from "../pages/Users";

export function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route index element={<TrafficDashboard />} />
          <Route path="/top" element={<TopConsumers />} />
          <Route path="/top/urls" element={<TopUrls />} />
          <Route path="/top/filiales/:name" element={<FilialeEquipments />} />
          <Route element={<AdminRoute />}>
            <Route path="/backoffice" element={<Backoffice />} />
            <Route path="/utilisateurs" element={<Users />} />
            <Route path="/utilisateurs/:id" element={<UserEdit />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}