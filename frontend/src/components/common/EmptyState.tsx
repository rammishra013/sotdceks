import { Inbox } from 'lucide-react'

interface EmptyStateProps {
  title?: string
  description?: string
  icon?: React.ReactNode
}

export default function EmptyState({
  title = 'No data yet',
  description = 'Data will appear here once available.',
  icon,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-16 gap-3">
      {icon || <Inbox size={48} className="text-v-grid" />}
      <h3 className="text-lg font-medium text-v-muted">{title}</h3>
      <p className="text-sm text-v-muted/70 max-w-sm text-center">{description}</p>
    </div>
  )
}
