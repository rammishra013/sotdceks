import { Shield, ShieldAlert, ShieldCheck, ShieldX } from 'lucide-react'

const stageConfig: Record<number, { label: string; color: string; bgColor: string; icon: React.ReactNode }> = {
  1: {
    label: 'Good',
    color: 'text-v-green',
    bgColor: 'bg-v-green/20 text-v-green',
    icon: <ShieldCheck className="w-4 h-4" />,
  },
  2: {
    label: 'Fair',
    color: 'text-v-yellow',
    bgColor: 'bg-v-yellow/20 text-v-yellow',
    icon: <Shield className="w-4 h-4" />,
  },
  3: {
    label: 'Poor',
    color: 'text-v-orange',
    bgColor: 'bg-v-orange/20 text-v-orange',
    icon: <ShieldAlert className="w-4 h-4" />,
  },
  4: {
    label: 'Critical',
    color: 'text-v-red',
    bgColor: 'bg-v-red/20 text-v-red',
    icon: <ShieldX className="w-4 h-4" />,
  },
}

interface Props {
  stage: number
  label?: string
  size?: 'sm' | 'md' | 'lg'
}

export default function ConditionStageBadge({ stage, label, size = 'md' }: Props) {
  const config = stageConfig[stage] || stageConfig[4]
  const displayLabel = label || config.label

  const sizeClasses = {
    sm: 'px-2 py-0.5 text-xs gap-1',
    md: 'px-3 py-1 text-sm gap-1.5',
    lg: 'px-4 py-2 text-base gap-2',
  }

  return (
    <span
      className={`inline-flex items-center rounded-full font-semibold ${config.bgColor} ${sizeClasses[size]}`}
    >
      {config.icon}
      Stage {stage} — {displayLabel}
    </span>
  )
}
