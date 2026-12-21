import { Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { RequireStaff } from "./components/RequireStaff";
import { Bulletin } from "./pages/Bulletin";
import { Calendar } from "./pages/Calendar";
import { Desk } from "./pages/desk/Desk";
import { Edition } from "./pages/Edition";
import { Login } from "./pages/Login";
import { NewRace } from "./pages/setup/NewRace";
import { Setup } from "./pages/setup/Setup";
import { Stage } from "./pages/Stage";
import { Races } from "./pages/Races";
import { StaffHome } from "./pages/staff/StaffHome";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Calendar />} />
        <Route path="/races" element={<Races />} />
        <Route path="/editions/:id" element={<Edition />} />
        <Route path="/stages/:id" element={<Stage />} />
        <Route path="/stages/:id/bulletins/:number" element={<Bulletin />} />
        <Route path="/login" element={<Login />} />
        <Route element={<RequireStaff />}>
          <Route path="/staff" element={<StaffHome />} />
          <Route path="/staff/stages/:id" element={<Desk />} />
          <Route path="/staff/races/new" element={<NewRace />} />
          <Route path="/staff/editions/:id/setup/:step?" element={<Setup />} />
        </Route>
        <Route path="*" element={<p className="muted">This page does not exist.</p>} />
      </Route>
    </Routes>
  );
}

