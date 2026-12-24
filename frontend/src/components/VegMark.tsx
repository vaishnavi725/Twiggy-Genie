interface Props {
  vegType: 'veg' | 'egg' | 'nonveg' | string
  size?: 'sm' | 'md'
}

/** Crisp Indian-style dietary indicator mark (square outline with dot/triangle). */
export function VegMark({ vegType, size = 'sm' }: Props) {
  const outer = size === 'md' ? 'h-4 w-4' : 'h-3.5 w-3.5'
  if (vegType === 'veg') {
    return (
      <span
        aria-label="Vegetarian"
        title="Vegetarian"
        className={`inline-flex ${outer} shrink-0 items-center justify-center rounded-[3px] border-[1.5px] border-emeraldv bg-surface`}
      >
        <span className="h-1.5 w-1.5 rounded-full bg-emeraldv" />
      </span>
    )
  }
  if (vegType === 'egg') {
    return (
      <span
        aria-label="Contains egg"
        title="Contains egg"
        className={`inline-flex ${outer} shrink-0 items-center justify-center rounded-[3px] border-[1.5px] border-hazard bg-surface`}
      >
        <span className="h-1.5 w-1.5 rounded-full bg-hazard" />
      </span>
    )
  }
  return (
    <span
      aria-label="Non-vegetarian"
      title="Non-vegetarian"
      className={`inline-flex ${outer} shrink-0 items-center justify-center rounded-[3px] border-[1.5px] border-crimsonv bg-surface`}
    >
      <span
        className="block h-0 w-0"
        style={{
          borderLeft: '3.5px solid transparent',
          borderRight: '3.5px solid transparent',
          borderBottom: '6px solid #BE123C',
        }}
      />
    </span>
  )
}
