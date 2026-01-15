import React from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';

/**
 * EngagementChart displays real-time engagement timeline
 * @param {Object} props
 * @param {Array} props.data - Timeline data points
 */
function EngagementChart({ data }) {
  if (!data || data.length === 0) {
    return (
      <div className="chart-container">
        <div
          className="empty-state"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            height: '100%',
          }}
        >
          <div>
            <svg
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
              strokeWidth={1.5}
              stroke="currentColor"
              style={{ width: 48, height: 48, margin: '0 auto 1rem' }}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 013 19.875v-6.75zM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V8.625zM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 01-1.125-1.125V4.125z"
              />
            </svg>
            <p>Waiting for engagement data...</p>
          </div>
        </div>
      </div>
    );
  }

  // Custom tooltip
  const CustomTooltip = ({ active, payload, label }) => {
    if (active && payload && payload.length) {
      return (
        <div
          style={{
            background: 'var(--bg-secondary)',
            border: '1px solid var(--border-color)',
            borderRadius: 8,
            padding: '0.75rem',
          }}
        >
          <p style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>
            {label}
          </p>
          <p style={{ color: 'var(--accent-blue)', fontWeight: 600 }}>
            Engagement: {payload[0].value.toFixed(1)}%
          </p>
          {payload[1] && (
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.875rem' }}>
              Students: {payload[1].value}
            </p>
          )}
        </div>
      );
    }
    return null;
  };

  return (
    <div className="chart-container">
      <ResponsiveContainer width="100%" height={200}>
        <LineChart
          data={data}
          margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
        >
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="var(--border-color)"
            vertical={false}
          />
          <XAxis
            dataKey="timestamp"
            tick={{ fill: 'var(--text-muted)', fontSize: 10 }}
            axisLine={{ stroke: 'var(--border-color)' }}
            tickLine={false}
            interval="preserveStartEnd"
          />
          <YAxis
            domain={[0, 100]}
            tick={{ fill: 'var(--text-muted)', fontSize: 10 }}
            axisLine={{ stroke: 'var(--border-color)' }}
            tickLine={false}
            tickFormatter={(value) => `${value}%`}
          />
          <Tooltip content={<CustomTooltip />} />
          
          {/* Reference lines for thresholds */}
          <ReferenceLine
            y={70}
            stroke="var(--accent-green)"
            strokeDasharray="5 5"
            strokeOpacity={0.5}
          />
          <ReferenceLine
            y={40}
            stroke="var(--accent-red)"
            strokeDasharray="5 5"
            strokeOpacity={0.5}
          />
          
          {/* Engagement line */}
          <Line
            type="monotone"
            dataKey="engagement"
            stroke="var(--accent-blue)"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 4, fill: 'var(--accent-blue)' }}
          />
          
          {/* Student count (secondary) */}
          <Line
            type="monotone"
            dataKey="students"
            stroke="var(--text-muted)"
            strokeWidth={1}
            strokeDasharray="3 3"
            dot={false}
            yAxisId={0}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export default EngagementChart;
