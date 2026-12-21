import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../api/auth";
import { Loading } from "./Layout";

/** Staff pages: send anyone not signed in to the sign-in page, then back. */
export function RequireStaff() {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <Loading />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Outlet />;
}
