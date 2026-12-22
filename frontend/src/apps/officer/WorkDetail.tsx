import { useParams } from "react-router-dom";
import { PlaceholderCard } from "../../components/PlaceholderCard";

export default function WorkDetail() {
  const { id } = useParams();
  return (
    <PlaceholderCard
      title={`Work Detail (${id ?? ""})`}
      phase="Phase 2–6"
      description="Task graph, critical path, statuses, evidence, file references, append-only audit trail, and publish control."
    />
  );
}
