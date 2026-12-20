import { Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/shell/AppShell";
import { Inbox } from "@/views/Inbox";
import { Traces } from "@/views/Traces";
import { TraceDetail } from "@/views/TraceDetail";
import { Bench } from "@/views/Bench";
import { Permissions } from "@/views/Permissions";

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Inbox />} />
        <Route path="traces" element={<Traces />} />
        <Route path="traces/:taskId" element={<TraceDetail />} />
        <Route path="bench" element={<Bench />} />
        <Route path="permissions" element={<Permissions />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
