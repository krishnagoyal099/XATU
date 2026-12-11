import { AlertCircle } from 'lucide-react'

export default function ErrorState({
  error,
  onRetry,
}: {
  error: Error
  onRetry?: () => void
}) {
  return (
    <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
      <div className="flex items-start gap-2">
        <AlertCircle className="h-4 w-4 mt-0.5 shrink-0" />
        <div className="flex-1">
          <div className="font-medium">Something went wrong</div>
          <div className="text-xs mt-0.5">{error.message}</div>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="mt-2 text-xs font-medium underline"
            >
              Try again
            </button>
          )}
        </div>
      </div>
    </div>
  )
}