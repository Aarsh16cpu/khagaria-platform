interface PlaceholderCardProps {
  title: string;
  phase: string;
  description: string;
}

export function PlaceholderCard({ title, phase, description }: PlaceholderCardProps) {
  return (
    <section className="bg-white border border-slate-200 rounded-md p-6">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500 mb-1">
        {phase}
      </div>
      <h1 className="text-xl font-semibold text-slate-900 mb-2">{title}</h1>
      <p className="text-sm text-slate-600">{description}</p>
    </section>
  );
}
