import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  Play, 
  Bot, 
  Activity, 
  FileText, 
  Wifi, 
  WifiOff, 
  CheckCircle, 
  AlertCircle,
  Clock,
  Zap
} from 'lucide-react';
import './App.css';

const API_BASE_URL = process.env.NODE_ENV === 'production' 
  ? 'http://localhost:8000' 
  : 'http://localhost:8000';

const WS_URL = process.env.NODE_ENV === 'production'
  ? 'ws://localhost:8000/ws'
  : 'ws://localhost:8000/ws';

function App() {
  // Form state
  const [formData, setFormData] = useState({
    customer_name: 'John Doe',
    email: 'john.doe@example.com',
    query: 'I am having trouble with my software installation. The application crashes every time I try to launch it after the recent update. Can you please help me resolve this issue?',
    priority: 'medium',
    ticket_id: ''
  });

  // Workflow state
  const [isRunning, setIsRunning] = useState(false);
  const [workflowId, setWorkflowId] = useState(null);
  const [logs, setLogs] = useState([]);
  const [finalOutput, setFinalOutput] = useState(null);
  const [workflowStatus, setWorkflowStatus] = useState('pending');
  const [currentStage, setCurrentStage] = useState(0);
  const [stageStatuses, setStageStatuses] = useState({});
  
  // WebSocket state
  const [wsConnected, setWsConnected] = useState(false);
  const ws = useRef(null);
  const logContainerRef = useRef(null);

  // Generate ticket ID on component mount
  useEffect(() => {
    setFormData(prev => ({
      ...prev,
      ticket_id: `TICKET-${Date.now()}-${Math.random().toString(36).substr(2, 9).toUpperCase()}`
    }));
  }, []);

  useEffect(() => {
    let reconnectTimeout = null; // track reconnection timer

    const connectWebSocket = () => {
      // Prevent creating multiple connections
      if (ws.current && ws.current.readyState === WebSocket.OPEN) return;

      ws.current = new WebSocket(WS_URL);

      ws.current.onopen = () => {
        setWsConnected(true);
        console.log('WebSocket connected');
      };

      ws.current.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);

          if (message.type === 'log') {
            setLogs(prev => [...prev, {
              ...message.data,
              timestamp: new Date(message.data.timestamp)
            }]);
          } else if (message.type === 'stage_update') {
            const stageInfo = message.data;
            setCurrentStage(stageInfo.stage_id);
            setStageStatuses(prev => ({
              ...prev,
              [stageInfo.stage_id]: {
                name: stageInfo.stage_name,
                status: stageInfo.status,
                timestamp: new Date(stageInfo.timestamp)
              }
            }));
          }
        } catch (error) {
          console.error('Error parsing WebSocket message:', error);
        }
      };

      ws.current.onclose = () => {
        setWsConnected(false);
        console.log('WebSocket disconnected');
        // Reconnect safely
        reconnectTimeout = setTimeout(connectWebSocket, 3000);
      };

      ws.current.onerror = (error) => {
        console.error('WebSocket error:', error);
        setWsConnected(false);
      };
    };

    connectWebSocket();

    return () => {
      if (ws.current) {
        ws.current.onclose = null; // prevent triggering reconnect
        ws.current.close();
      }
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
    };
  }, []);

  // Auto-scroll logs
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [logs]);

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (isRunning) return;
    
    setIsRunning(true);
    setLogs([]);
    setFinalOutput(null);
    setWorkflowStatus('running');
    setCurrentStage(0);
    setStageStatuses({});
    
    try {
      const response = await axios.post(`${API_BASE_URL}/api/workflow/start`, formData, {
        headers: {
          'Content-Type': 'application/json',
        },
        timeout: 300000, // 5 minutes timeout
      });
      
      setWorkflowId(response.data.workflow_id);
      setWorkflowStatus(response.data.status);
      setFinalOutput(response.data.final_output);
      
      // // If logs are not coming through WebSocket, use the response logs
      // if (!wsConnected && response.data.logs) {
      //   setLogs(response.data.logs.map(log => ({
      //     ...log,
      //     timestamp: new Date(log.timestamp)
      //   })));
      // }
      
    } catch (error) {
      console.error('Workflow execution failed:', error);
      setWorkflowStatus('failed');
      setLogs(prev => [...prev, {
        timestamp: new Date(),
        stage: 'SYSTEM',
        level: 'error',
        message: `Workflow execution failed: ${error.response?.data?.detail || error.message}`,
        data: {}
      }]);
    } finally {
      setIsRunning(false);
    }
  };

  const handleClear = () => {
    setLogs([]);
    setFinalOutput(null);
    setWorkflowStatus('pending');
    setWorkflowId(null);
    setCurrentStage(0);
    setStageStatuses({});
  };

  const generateNewTicketId = () => {
    setFormData(prev => ({
      ...prev,
      ticket_id: `TICKET-${Date.now()}-${Math.random().toString(36).substr(2, 9).toUpperCase()}`
    }));
  };

  // Define workflow stages
  const workflowStages = [
    { id: 1, name: 'INTAKE', emoji: '📥', description: 'Accept payload' },
    { id: 2, name: 'UNDERSTAND', emoji: '🧠', description: 'Parse request and extract entities' },
    { id: 3, name: 'PREPARE', emoji: '🛠️', description: 'Normalize fields and enrich records' },
    { id: 4, name: 'ASK', emoji: '❓', description: 'Ask clarifying questions' },
    { id: 5, name: 'WAIT', emoji: '⏳', description: 'Extract and store answers' },
    { id: 6, name: 'RETRIEVE', emoji: '📚', description: 'Search knowledge base' },
    { id: 7, name: 'DECIDE', emoji: '⚖️', description: 'Evaluate solutions and escalation' },
    { id: 8, name: 'UPDATE', emoji: '🔄', description: 'Update and close tickets' },
    { id: 9, name: 'CREATE', emoji: '✍️', description: 'Generate customer response' },
    { id: 10, name: 'DO', emoji: '🏃', description: 'Execute API calls and notifications' },
    { id: 11, name: 'COMPLETE', emoji: '✅', description: 'Generate final output' }
  ];

  const getStageStatus = (stageId) => {
    if (stageId < currentStage) return 'completed';
    if (stageId === currentStage && isRunning) return 'running';
    if (stageId === currentStage && !isRunning && workflowStatus === 'completed') return 'completed';
    if (stageId === currentStage && !isRunning && workflowStatus === 'failed') return 'failed';
    return 'pending';
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'running':
        return <Activity className="animate-spin" size={16} />;
      case 'completed':
        return <CheckCircle size={16} />;
      case 'failed':
        return <AlertCircle size={16} />;
      default:
        return <Clock size={16} />;
    }
  };

  const getLevelIcon = (level) => {
    switch (level) {
      case 'error':
        return '❌';
      case 'warning':
        return '⚠️';
      case 'info':
        return 'ℹ️';
      case 'debug':
        return '🔍';
      default:
        return '📝';
    }
  };

  const formatTimestamp = (timestamp) => {
    return timestamp.toLocaleTimeString('en-US', { 
      hour12: false, 
      hour: '2-digit', 
      minute: '2-digit', 
      second: '2-digit',
      fractionalSecondDigits: 3
    });
  };

  return (
    <div className="app-container">
      {/* Connection Status */}
      <div className={`connection-status ${wsConnected ? 'connection-connected' : 'connection-disconnected'}`}>
        {wsConnected ? <Wifi size={16} /> : <WifiOff size={16} />}
        {wsConnected ? 'Connected' : 'Disconnected'}
      </div>

      {/* Header */}
      <header className="header">
        <h1>
          <Bot className="inline mr-2" size={40} />
          Langie - LangGraph Agent
        </h1>
        <p>Structured Customer Support Workflow Automation</p>
      </header>

      {/* Stage Progress Indicator */}
      {(isRunning || workflowStatus === 'completed' || workflowStatus === 'failed') && (
        <div className="panel mb-6 max-w-1400px mx-auto">
          <div className="panel-header">
            <Activity size={24} />
            Workflow Progress
            <span className="ml-auto text-sm">
              Stage {currentStage} of {workflowStages.length}
            </span>
          </div>
          <div className="panel-content">
            <div className="stage-progress-container">
              {workflowStages.map((stage, index) => {
                const status = getStageStatus(stage.id);
                return (
                  <div 
                    key={stage.id}
                    className={`stage-item ${status}`}
                  >
                    <div className="stage-connector">
                      {index < workflowStages.length - 1 && (
                        <div className={`connector-line ${status === 'completed' ? 'completed' : ''}`} />
                      )}
                    </div>
                    <div className="stage-content">
                      <div className={`stage-icon ${status}`}>
                        {status === 'running' && (
                          <div className="stage-spinner">
                            <Activity size={16} className="animate-spin" />
                          </div>
                        )}
                        {status === 'completed' && <CheckCircle size={16} />}
                        {status === 'failed' && <AlertCircle size={16} />}
                        {status === 'pending' && (
                          <span className="stage-emoji">{stage.emoji}</span>
                        )}
                      </div>
                      <div className="stage-info">
                        <div className="stage-name">{stage.name}</div>
                        <div className="stage-description">{stage.description}</div>
                        {stageStatuses[stage.id] && (
                          <div className="stage-timestamp">
                            {formatTimestamp(stageStatuses[stage.id].timestamp)}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="main-content">
        {/* Input Panel */}
        <div className="panel">
          <div className="panel-header">
            <FileText size={24} />
            Customer Support Input
          </div>
          <div className="panel-content">
            <form onSubmit={handleSubmit} className="input-form">
              <div className="form-group">
                <label className="form-label">Customer Name</label>
                <input
                  type="text"
                  name="customer_name"
                  value={formData.customer_name}
                  onChange={handleInputChange}
                  className="form-input"
                  required
                  disabled={isRunning}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Email Address</label>
                <input
                  type="email"
                  name="email"
                  value={formData.email}
                  onChange={handleInputChange}
                  className="form-input"
                  required
                  disabled={isRunning}
                />
              </div>

              <div className="form-group">
                <label className="form-label">Support Query</label>
                <textarea
                  name="query"
                  value={formData.query}
                  onChange={handleInputChange}
                  className="form-input form-textarea"
                  rows={6}
                  required
                  disabled={isRunning}
                  placeholder="Describe the customer's issue or request..."
                />
              </div>

              <div className="form-group">
                <label className="form-label">Priority Level</label>
                <select
                  name="priority"
                  value={formData.priority}
                  onChange={handleInputChange}
                  className="form-select"
                  disabled={isRunning}
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="critical">Critical</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Ticket ID</label>
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    name="ticket_id"
                    value={formData.ticket_id}
                    onChange={handleInputChange}
                    className="form-input flex-1"
                    required
                    disabled={isRunning}
                  />
                  <button
                    type="button"
                    onClick={generateNewTicketId}
                    className="btn btn-secondary"
                    disabled={isRunning}
                    title="Generate new ticket ID"
                  >
                    🎲
                  </button>
                </div>
              </div>

              <div className="flex gap-3 mt-6">
                <button
                  type="submit"
                  className="btn btn-primary flex-1"
                  disabled={isRunning}
                >
                  {isRunning ? (
                    <>
                      <div className="loading-spinner" />
                      Processing Workflow...
                    </>
                  ) : (
                    <>
                      <Play size={16} />
                      Start Workflow
                    </>
                  )}
                </button>
                
                <button
                  type="button"
                  onClick={handleClear}
                  className="btn btn-secondary"
                  disabled={isRunning}
                >
                  Clear Logs
                </button>
              </div>

              {workflowStatus && workflowStatus !== 'pending' && (
                <div className="mt-4">
                  <div className={`status-indicator status-${workflowStatus}`}>
                    {getStatusIcon(workflowStatus)}
                    Workflow Status: {workflowStatus.charAt(0).toUpperCase() + workflowStatus.slice(1)}
                  </div>
                </div>
              )}
            </form>
          </div>
        </div>

        {/* Logs Panel */}
        <div className="panel">
          <div className="panel-header">
            <Zap size={24} />
            Real-time Workflow Logs
            {logs.length > 0 && (
              <span className="ml-auto bg-white bg-opacity-20 px-2 py-1 rounded text-sm">
                {logs.length} entries
              </span>
            )}
          </div>
          <div className="panel-content">
            <div className="log-container">
              <div className="log-content" ref={logContainerRef}>
                {logs.length === 0 ? (
                  <div className="empty-state">
                    <div className="empty-state-icon">📋</div>
                    <p>No workflow logs yet.</p>
                    <p>Start a workflow to see real-time execution logs here.</p>
                  </div>
                ) : (
                  logs.map((log, index) => (
                    <div key={index} className={`log-entry ${log.level} fade-in`}>
                      <div className="flex items-start">
                        <span className="log-timestamp">
                          {formatTimestamp(log.timestamp)}
                        </span>
                        <span className="log-stage">
                          {log.stage}
                        </span>
                        <span className="mr-2">
                          {getLevelIcon(log.level)}
                        </span>
                        <span className="flex-1">
                          {log.message}
                        </span>
                      </div>
                      {Object.keys(log.data).length > 0 && (
                        <div className="mt-2 text-xs opacity-75">
                          <pre>{JSON.stringify(log.data, null, 2)}</pre>
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Final Output */}
      {finalOutput && (
        <div className="panel mt-6 max-w-1400px mx-auto">
          <div className="panel-header">
            <CheckCircle size={24} />
            Final Workflow Output
          </div>
          <div className="panel-content">
            <div className="json-display">
              {JSON.stringify(finalOutput, null, 2)}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;