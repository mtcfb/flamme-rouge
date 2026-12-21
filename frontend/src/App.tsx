import { Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { Bulletin } from "./pages/Bulletin";
import { Calendar } from "./pages/Calendar";
import { Edition } from "./pages/Edition";
import { Login } from "./pages/Login";
import { Stage } from "./pages/Stage";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Calendar />} />
        <Route path="/editions/:id" element={<Edition />} />
        <Route path="/stages/:id" element={<Stage />} />
        <Route path="/stages/:id/bulletins/:number" element={<Bulletin />} />
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<p className="muted">This page does not exist.</p>} />
      </Route>
    </Routes>
  );
}
