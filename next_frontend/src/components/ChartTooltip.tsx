
interface ChartTooltipEntry {
  name?: string;
  value?: number | string;
  color?: string;
  payload?: {
    fill?: string;
    color?: string;
  };
}

interface ChartTooltipProps {
  active?: boolean;
  payload?: ChartTooltipEntry[];
  label?: string | number;
}

export function ChartTooltip({
  active,
  payload,
  label,
}: ChartTooltipProps) {
  if (!active || !payload?.length) {
    return null;
  }

  return (
    <div className="rounded-lg border bg-popover px-3 py-2 text-xs shadow-card">
      {label !== undefined && label !== null && (
        <p className="mb-1 font-semibold uppercase tracking-wide">
          {label}
        </p>
      )}

      {payload.map((entry, index) => {
        const color =
          entry.color ??
          entry.payload?.color ??
          entry.payload?.fill;

        return (
          <p
            key={`${entry.name ?? "series"}-${index}`}
            className="flex items-center gap-2"
          >
            {color && (
              <span
                className="h-2 w-2 shrink-0 rounded-full"
                style={{ backgroundColor: color }}
              />
            )}

            <span className="capitalize text-muted-foreground">
              {entry.name ?? "Value"}
            </span>

            <span className="ml-auto pl-3 font-semibold tabular-nums">
              {entry.value ?? "—"}
            </span>
          </p>
        );
      })}
    </div>
  );
}
