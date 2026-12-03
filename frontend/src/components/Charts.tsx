import { Box, Card, CardContent, Typography, useTheme } from '@mui/material';
import type { ReactNode } from 'react';
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis }
  from 'recharts';

import { severityColor } from '@/theme/theme';

/** Two-series palette validated for CVD separation / contrast with dataviz validate_palette.js (light + dark). */
export function useSeriesColors() {
  const dark = useTheme().palette.mode === 'dark';
  return dark ? { reported: '#D07A26', repaired: '#0E7A45', single: '#0E7A45' }
    : { reported: '#D4761A', repaired: '#08703F', single: '#08703F' };
}

function useAxis() {
  const t = useTheme();
  return {
    tick: { fill: t.palette.text.secondary, fontSize: 12 },
    grid: t.palette.divider,
    tooltip: {
      contentStyle: { background: t.palette.background.paper, border: `1px solid ${t.palette.divider}`, borderRadius: 8,
        color: t.palette.text.primary, fontSize: 13 },
      cursor: { fill: t.palette.action.hover, stroke: t.palette.divider },
    },
  };
}

export function ChartCard({ title, subtitle, children, height = 260 }: {
  title: string; subtitle?: string; children: ReactNode; height?: number;
}) {
  return (
    <Card>
      <CardContent>
        <Typography variant="h6">{title}</Typography>
        {subtitle && <Typography variant="caption" color="text.secondary">{subtitle}</Typography>}
        <Box sx={{ height, mt: 1.5 }}>{children}</Box>
      </CardContent>
    </Card>
  );
}

export function TrendChart({ data }: { data: { date: string; reported: number; repaired: number }[] }) {
  const c = useSeriesColors();
  const a = useAxis();
  return (
    <ResponsiveContainer>
      <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -16 }}>
        <CartesianGrid stroke={a.grid} vertical={false} />
        <XAxis dataKey="date" tick={a.tick} tickFormatter={(d: string) => d.slice(5)} minTickGap={24} tickLine={false}
          axisLine={false} />
        <YAxis allowDecimals={false} tick={a.tick} tickLine={false} axisLine={false} />
        <Tooltip {...a.tooltip} />
        <Legend iconType="plainline" wrapperStyle={{ fontSize: 13 }} />
        <Line type="monotone" dataKey="reported" name="Reported" stroke={c.reported} strokeWidth={2} dot={false}
          activeDot={{ r: 5 }} />
        <Line type="monotone" dataKey="repaired" name="Repaired" stroke={c.repaired} strokeWidth={2}
          strokeDasharray="5 3" dot={false} activeDot={{ r: 5 }} />
      </LineChart>
    </ResponsiveContainer>
  );
}

/** Single-series magnitude bars (one hue; the category name is on the axis). */
export function HBarChart({ data, valueLabel }: { data: { name: string; value: number }[]; valueLabel: string }) {
  const c = useSeriesColors();
  const a = useAxis();
  return (
    <ResponsiveContainer>
      <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 8 }} barCategoryGap={6}>
        <CartesianGrid stroke={a.grid} horizontal={false} />
        <XAxis type="number" allowDecimals={false} tick={a.tick} tickLine={false} axisLine={false} />
        <YAxis type="category" dataKey="name" width={140} tick={a.tick} tickLine={false} axisLine={false} />
        <Tooltip {...a.tooltip} formatter={(v: number) => [v, valueLabel]} />
        <Bar dataKey="value" name={valueLabel} fill={c.single} radius={[0, 4, 4, 0]} maxBarSize={22} />
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Severity uses its semantic colours, always paired with the level name on the axis. */
export function SeverityBars({ data }: { data: Record<string, number> }) {
  const a = useAxis();
  const rows = ['critical', 'high', 'medium', 'low', 'unassessed'].map((k) => ({ name: k, value: data[k] ?? 0 }));
  return (
    <ResponsiveContainer>
      <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: -16 }} barCategoryGap={8}>
        <CartesianGrid stroke={a.grid} vertical={false} />
        <XAxis dataKey="name" tick={a.tick} tickLine={false} axisLine={false} />
        <YAxis allowDecimals={false} tick={a.tick} tickLine={false} axisLine={false} />
        <Tooltip {...a.tooltip} formatter={(v: number) => [v, 'Open reports']} />
        <Bar dataKey="value" radius={[4, 4, 0, 0]} maxBarSize={44}>
          {rows.map((r) => <Cell key={r.name} fill={severityColor[r.name] ?? '#8A8A82'} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
