import React from 'react';

/**
 * AlertPanel displays engagement alerts and warnings
 * @param {Object} props
 * @param {Array} props.alerts - Array of alert objects
 */
function AlertPanel({ alerts }) {
  if (!alerts || alerts.length === 0) {
    return (
      <div className="alert-panel">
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
              d="M9 12.75L11.25 15 15 9.75M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
          <p>No alerts</p>
          <p style={{ fontSize: '0.75rem', opacity: 0.7 }}>
            Everything looks good!
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="alert-panel">
      {alerts.map((alert) => (
        <AlertItem key={alert.id} alert={alert} />
      ))}
    </div>
  );
}

/**
 * Individual alert item component
 */
function AlertItem({ alert }) {
  const { type, title, message, timestamp } = alert;

  // Format time
  const formatTime = (date) => {
    return new Date(date).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  };

  // Get icon based on type
  const AlertIcon = () => {
    if (type === 'warning') {
      return (
        <svg
          className="alert-icon"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
          strokeWidth={1.5}
          stroke="currentColor"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126zM12 15.75h.007v.008H12v-.008z"
          />
        </svg>
      );
    }

    return (
      <svg
        className="alert-icon"
        xmlns="http://www.w3.org/2000/svg"
        fill="none"
        viewBox="0 0 24 24"
        strokeWidth={1.5}
        stroke="currentColor"
      >
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          d="M12 9v3.75m9-.75a9 9 0 11-18 0 9 9 0 0118 0zm-9 3.75h.008v.008H12v-.008z"
        />
      </svg>
    );
  };

  return (
    <div className={`alert-item ${type}`}>
      <AlertIcon />
      <div className="alert-content">
        <h4>{title}</h4>
        <p>{message}</p>
        <p style={{ marginTop: '0.25rem', opacity: 0.7 }}>
          {formatTime(timestamp)}
        </p>
      </div>
    </div>
  );
}

export default AlertPanel;
