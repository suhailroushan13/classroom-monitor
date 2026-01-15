import React from 'react';

/**
 * ClassroomStats displays aggregated classroom engagement metrics
 * @param {Object} props
 * @param {Object} props.classroom - Classroom engagement data
 */
function ClassroomStats({ classroom }) {
  if (!classroom) {
    return (
      <div className="stats-grid">
        <StatCard label="Students" value="--" />
        <StatCard label="Attentive" value="--" className="attentive" />
        <StatCard label="Distracted" value="--" className="distracted" />
        <StatCard label="Engagement" value="--" className="engagement" />
      </div>
    );
  }

  const { student_count, average_score, state_distribution } = classroom;

  // Calculate counts
  const attentiveCount = state_distribution?.attentive || 0;
  const distractedCount =
    (state_distribution?.distracted || 0) +
    (state_distribution?.using_phone || 0) +
    (state_distribution?.head_down || 0);
  const neutralCount = state_distribution?.neutral || 0;

  // Format engagement percentage
  const engagementPercent = Math.round(average_score * 100);

  return (
    <div className="stats-grid">
      <StatCard
        label="Students"
        value={student_count}
        icon={
          <svg
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            strokeWidth={1.5}
            stroke="currentColor"
            style={{ width: 20, height: 20 }}
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M15 19.128a9.38 9.38 0 002.625.372 9.337 9.337 0 004.121-.952 4.125 4.125 0 00-7.533-2.493M15 19.128v-.003c0-1.113-.285-2.16-.786-3.07M15 19.128v.106A12.318 12.318 0 018.624 21c-2.331 0-4.512-.645-6.374-1.766l-.001-.109a6.375 6.375 0 0111.964-3.07M12 6.375a3.375 3.375 0 11-6.75 0 3.375 3.375 0 016.75 0zm8.25 2.25a2.625 2.625 0 11-5.25 0 2.625 2.625 0 015.25 0z"
            />
          </svg>
        }
      />
      <StatCard
        label="Attentive"
        value={attentiveCount}
        className="attentive"
        subtitle={student_count > 0 ? `${Math.round((attentiveCount / student_count) * 100)}%` : ''}
      />
      <StatCard
        label="Distracted"
        value={distractedCount}
        className="distracted"
        subtitle={student_count > 0 ? `${Math.round((distractedCount / student_count) * 100)}%` : ''}
      />
      <StatCard
        label="Engagement"
        value={`${engagementPercent}%`}
        className="engagement"
        isPercentage
      />
    </div>
  );
}

/**
 * Individual stat card component
 */
function StatCard({ label, value, className = '', icon, subtitle, isPercentage }) {
  // Determine color class for percentage values
  let colorClass = className;
  if (isPercentage && typeof value === 'string') {
    const numValue = parseInt(value);
    if (numValue >= 70) colorClass = 'attentive';
    else if (numValue >= 40) colorClass = 'neutral';
    else colorClass = 'distracted';
  }

  return (
    <div className={`stat-card ${colorClass}`}>
      {icon && <div style={{ marginBottom: '0.5rem', opacity: 0.7 }}>{icon}</div>}
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {subtitle && (
        <div
          style={{
            fontSize: '0.75rem',
            color: 'var(--text-muted)',
            marginTop: '0.25rem',
          }}
        >
          {subtitle}
        </div>
      )}
    </div>
  );
}

export default ClassroomStats;
