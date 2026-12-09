import { BrowserRouter, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import AdaptionLab from "./pages/AdaptionLab";
import DatasetExplorer from "./pages/DatasetExplorer";
import EvaluationCenter from "./pages/EvaluationCenter";
import EvidenceExplorer from "./pages/EvidenceExplorer";
import GraphPage from "./pages/GraphPage";
import ModelStudio from "./pages/ModelStudio";
import Overview from "./pages/Overview";
import Reports from "./pages/Reports";
import ResearchIntelligence from "./pages/ResearchIntelligence";
import SettingsPage from "./pages/SettingsPage";
import Timeline from "./pages/Timeline";
import { AppProvider } from "./state";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="adaption" element={<AdaptionLab />} />
        <Route path="datasets" element={<DatasetExplorer />} />
        <Route path="models" element={<ModelStudio />} />
        <Route path="research" element={<ResearchIntelligence />} />
        <Route path="graph" element={<GraphPage />} />
        <Route path="evidence" element={<EvidenceExplorer />} />
        <Route path="evaluation" element={<EvaluationCenter />} />
        <Route path="reports" element={<Reports />} />
        <Route path="timeline" element={<Timeline />} />
        <Route path="settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return <AppProvider><BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}><AppRoutes /></BrowserRouter></AppProvider>;
}
