import { useParams } from "react-router-dom";
import { PlaceholderCard } from "../../components/PlaceholderCard";

export default function PublicWorkPage() {
  const { code } = useParams();
  return (
    <PlaceholderCard
      title={`Published Work (${code ?? ""})`}
      phase="Phase 6"
      description="Public stage timeline, cleared task summaries, responsible offices, deadlines, approved delay reason, and citizen feedback."
    />
  );
}
