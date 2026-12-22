export function LoadingState({ message = "Loading..." }: { message?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="bg-white border border-slate-200 rounded-md p-6 text-sm text-slate-600 flex items-center gap-3"
    >
      <span className="inline-block h-4 w-4 rounded-full border-2 border-slate-300 border-t-slate-800 animate-spin" />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description?: string;
}) {
  return (
    <div className="bg-white border border-dashed border-slate-300 rounded-md p-8 text-center space-y-1">
      <div className="text-sm font-medium text-slate-800">{title}</div>
      {description && <p className="text-xs text-slate-500">{description}</p>}
    </div>
  );
}

export function ErrorBanner({
  message,
  onDismiss,
}: {
  message: string;
  onDismiss?: () => void;
}) {
  return (
    <div
      role="alert"
      className="p-3 rounded-md border border-red-200 bg-red-50 text-sm text-red-800 flex items-start justify-between gap-3"
    >
      <span>{message}</span>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="text-xs font-medium text-red-900 underline shrink-0"
        >
          Dismiss
        </button>
      )}
    </div>
  );
}
