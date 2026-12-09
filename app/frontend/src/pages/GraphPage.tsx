import { AnalysisPicker } from "../components/AnalysisPicker";
import { KnowledgeGraph } from "../components/KnowledgeGraph";
import { SourceBanner } from "../components/Reconstruction";
import { Card, Loading, PageHeader } from "../components/ui";
import { useApp } from "../state";

export default function GraphPage() {
  const { analysis } = useApp();
  return (
    <>
      <PageHeader title="Knowledge Graph" description="Records are nodes; relationships are labelled directed edges (source → target). Drag nodes, zoom and pan; click a node or edge for details." />
      <Card className="mb-4"><AnalysisPicker /></Card>
      {!analysis ? <Loading /> : <><div className="mb-4"><SourceBanner analysis={analysis} /></div><KnowledgeGraph analysis={analysis} /></>}
    </>
  );
}
