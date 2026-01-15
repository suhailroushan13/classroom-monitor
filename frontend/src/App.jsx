import React, { useState, useEffect, useCallback } from 'react';
import LiveFeed from './components/LiveFeed';
import EngagementChart from './components/EngagementChart';
import StudentList from './components/StudentList';
import ClassroomStats from './components/ClassroomStats';
import AlertPanel from './components/AlertPanel';
import useWebSocket from './hooks/useWebSocket';

function App() {
  const [engagementData, setEngagementData] = useState(null);
  const [timelineData, setTimelineData] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [frameInfo, setFrameInfo] = useState({
    frameNumber: 0,
    processingTime: 0,
  });

  // WebSocket connection
  const { isConnected, lastMessage, sendMessage } = useWebSocket(
    'ws://localhost:8000/ws/live'
  );

  // Handle incoming WebSocket messages
  useEffect(() => {
    if (!lastMessage) return;

    if (lastMessage.type === 'engagement_update') {
      // Update engagement data
      setEngagementData({
        frame: lastMessage.frame,
        classroom: lastMessage.classroom,
        timestamp: lastMessage.timestamp,
      });

      // Update frame info
      setFrameInfo({
        frameNumber: lastMessage.frame_number,
        processingTime: lastMessage.processing_time_ms,
      });

      // Add to timeline
      setTimelineData((prev) => {
        const newPoint = {
          timestamp: new Date(lastMessage.timestamp).toLocaleTimeString(),
          engagement: lastMessage.classroom.average_score * 100,
          students: lastMessage.classroom.student_count,
        };
        // Keep last 60 points (about 30 seconds at 2Hz)
        const updated = [...prev, newPoint].slice(-60);
        return updated;
      });

      // Check for alerts
      const avgEngagement = lastMessage.classroom.average_score;
      if (avgEngagement < 0.4 && lastMessage.classroom.student_count > 0) {
        addAlert({
          type: 'warning',
          title: 'Low Class Engagement',
          message: `Class engagement dropped to ${(avgEngagement * 100).toFixed(0)}%`,
          timestamp: new Date(),
        });
      }

      // Check for phone usage
      const phoneUsers = lastMessage.classroom.students.filter(
        (s) => s.state === 'using_phone'
      );
      if (phoneUsers.length > 0) {
        phoneUsers.forEach((student) => {
          addAlert({
            type: 'alert',
            title: 'Phone Detected',
            message: `Student #${student.track_id} appears to be using a phone`,
            timestamp: new Date(),
          });
        });
      }
    }
  }, [lastMessage]);

  // Add alert with deduplication
  const addAlert = useCallback((alert) => {
    setAlerts((prev) => {
      // Check for duplicate in last 30 seconds
      const isDuplicate = prev.some(
        (a) =>
          a.title === alert.title &&
          new Date() - new Date(a.timestamp) < 30000
      );
      if (isDuplicate) return prev;

      // Add new alert and keep last 10
      return [{ ...alert, id: Date.now() }, ...prev].slice(0, 10);
    });
  }, []);

  // Clear old alerts periodically
  useEffect(() => {
    const interval = setInterval(() => {
      setAlerts((prev) =>
        prev.filter((a) => new Date() - new Date(a.timestamp) < 60000)
      );
    }, 10000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="dashboard">
      {/* Header */}
      <header className="header">
        <h1>
          <div className="logo" />
          Classroom Engagement Monitor
        </h1>
        <div className={`connection-status ${isConnected ? 'connected' : ''}`}>
          <span className="dot" />
          {isConnected ? 'Live' : 'Disconnected'}
        </div>
      </header>

      {/* Main Content */}
      <main className="main-content">
        {/* Live Video Feed */}
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Live Feed</h2>
            <span style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
              Frame #{frameInfo.frameNumber} • {frameInfo.processingTime.toFixed(0)}ms
            </span>
          </div>
          <LiveFeed
            frame={engagementData?.frame}
            isConnected={isConnected}
          />
          <ClassroomStats classroom={engagementData?.classroom} />
        </div>

        {/* Engagement Timeline */}
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Engagement Timeline</h2>
          </div>
          <EngagementChart data={timelineData} />
        </div>
      </main>

      {/* Sidebar */}
      <aside className="sidebar">
        {/* Student List */}
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Students</h2>
            <span style={{ color: 'var(--text-muted)', fontSize: '0.875rem' }}>
              {engagementData?.classroom?.student_count || 0} detected
            </span>
          </div>
          <StudentList students={engagementData?.classroom?.students || []} />
        </div>

        {/* Alerts */}
        <div className="card">
          <div className="card-header">
            <h2 className="card-title">Alerts</h2>
          </div>
          <AlertPanel alerts={alerts} />
        </div>
      </aside>

      {/* Footer */}
      <footer className="footer">
        <div className="footer-stats">
          <span>
            Session: {engagementData?.classroom?.student_count || 0} students
          </span>
          <span>
            Avg Engagement: {((engagementData?.classroom?.average_score || 0) * 100).toFixed(0)}%
          </span>
        </div>
        <span>
          {new Date().toLocaleDateString()} • Classroom Engagement Monitor v1.0
        </span>
      </footer>
    </div>
  );
}

export default App;
