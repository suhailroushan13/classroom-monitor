import React from 'react';

/**
 * StudentList displays individual student engagement status
 * @param {Object} props
 * @param {Array} props.students - Array of student engagement data
 */
function StudentList({ students }) {
  if (!students || students.length === 0) {
    return (
      <div className="student-list">
        <div className="empty-state">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            strokeWidth={1.5}
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M18 18.72a9.094 9.094 0 003.741-.479 3 3 0 00-4.682-2.72m.94 3.198l.001.031c0 .225-.012.447-.037.666A11.944 11.944 0 0112 21c-2.17 0-4.207-.576-5.963-1.584A6.062 6.062 0 016 18.719m12 0a5.971 5.971 0 00-.941-3.197m0 0A5.995 5.995 0 0012 12.75a5.995 5.995 0 00-5.058 2.772m0 0a3 3 0 00-4.681 2.72 8.986 8.986 0 003.74.477m.94-3.197a5.971 5.971 0 00-.94 3.197M15 6.75a3 3 0 11-6 0 3 3 0 016 0zm6 3a2.25 2.25 0 11-4.5 0 2.25 2.25 0 014.5 0zm-13.5 0a2.25 2.25 0 11-4.5 0 2.25 2.25 0 014.5 0z"
            />
          </svg>
          <p>No students detected</p>
        </div>
      </div>
    );
  }

  // Sort by engagement score (lowest first for attention)
  const sortedStudents = [...students].sort(
    (a, b) => a.engagement_score - b.engagement_score
  );

  return (
    <div className="student-list">
      {sortedStudents.map((student) => (
        <StudentItem key={student.track_id} student={student} />
      ))}
    </div>
  );
}

/**
 * Individual student item component
 */
function StudentItem({ student }) {
  const { track_id, engagement_score, state, expression, head_pose } = student;

  // Format state for display
  const formatState = (state) => {
    return state.replace(/_/g, ' ');
  };

  // Get score class
  const getScoreClass = (score) => {
    if (score >= 0.7) return 'high';
    if (score >= 0.4) return 'medium';
    return 'low';
  };

  // Get state icon
  const getStateIcon = (state) => {
    switch (state) {
      case 'attentive':
        return '✓';
      case 'neutral':
        return '○';
      case 'distracted':
        return '!';
      case 'using_phone':
        return '📱';
      case 'head_down':
        return '↓';
      default:
        return '?';
    }
  };

  // Format head pose info
  const getPoseInfo = () => {
    if (!head_pose) return null;
    const { yaw, pitch } = head_pose;
    if (Math.abs(yaw) > 20) return 'Looking ' + (yaw > 0 ? 'right' : 'left');
    if (pitch > 20) return 'Looking down';
    if (pitch < -15) return 'Looking up';
    return 'Forward';
  };

  return (
    <div className="student-item">
      <div className="student-info">
        <div className={`student-avatar ${state}`}>
          {getStateIcon(state)}
        </div>
        <div className="student-details">
          <h4>Student #{track_id}</h4>
          <span>{formatState(state)}</span>
          {expression && expression !== 'unknown' && (
            <span style={{ marginLeft: '0.5rem', opacity: 0.7 }}>
              • {expression}
            </span>
          )}
        </div>
      </div>
      <div className="student-meta">
        <div className={`student-score ${getScoreClass(engagement_score)}`}>
          {Math.round(engagement_score * 100)}%
        </div>
        {getPoseInfo() && (
          <div
            style={{
              fontSize: '0.625rem',
              color: 'var(--text-muted)',
              textAlign: 'right',
              marginTop: '0.25rem',
            }}
          >
            {getPoseInfo()}
          </div>
        )}
      </div>
    </div>
  );
}

export default StudentList;
