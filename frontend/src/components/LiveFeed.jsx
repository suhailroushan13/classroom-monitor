import React from 'react';

/**
 * LiveFeed component displays the video stream with engagement overlays
 * @param {Object} props
 * @param {string} props.frame - Base64 encoded JPEG frame
 * @param {boolean} props.isConnected - WebSocket connection status
 */
function LiveFeed({ frame, isConnected }) {
  if (!isConnected) {
    return (
      <div className="video-container">
        <div className="video-placeholder">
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
              d="M8.625 12a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H8.25m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H12m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0h-.375M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
          <p>Connecting to video stream...</p>
        </div>
      </div>
    );
  }

  if (!frame) {
    return (
      <div className="video-container">
        <div className="video-placeholder">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
            strokeWidth={1.5}
            stroke="currentColor"
          >
            <path
              strokeLinecap="round"
              d="M15.75 10.5l4.72-4.72a.75.75 0 011.28.53v11.38a.75.75 0 01-1.28.53l-4.72-4.72M4.5 18.75h9a2.25 2.25 0 002.25-2.25v-9a2.25 2.25 0 00-2.25-2.25h-9A2.25 2.25 0 002.25 7.5v9a2.25 2.25 0 002.25 2.25z"
            />
          </svg>
          <p>Waiting for video feed...</p>
          <p style={{ fontSize: '0.875rem', opacity: 0.7 }}>
            Make sure your webcam is connected
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="video-container">
      <img
        src={`data:image/jpeg;base64,${frame}`}
        alt="Live classroom feed"
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'contain',
        }}
      />
    </div>
  );
}

export default LiveFeed;
