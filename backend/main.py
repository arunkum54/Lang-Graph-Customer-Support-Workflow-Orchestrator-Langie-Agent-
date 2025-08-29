from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, List
from models import CustomerInput, WorkflowResponse, WorkflowState, LogEntry
from langgraph_agent import LangGraphAgent

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="LangGraph Customer Support Agent", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables
agent: LangGraphAgent = None
active_workflows: Dict[str, WorkflowState] = {}
websocket_connections: List[WebSocket] = []

@app.on_event("startup")
async def startup_event():
    """Initialize the LangGraph agent on startup"""
    global agent
    try:
        agent = LangGraphAgent("config.yaml")
        logger.info("LangGraph Agent initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize LangGraph Agent: {e}")
        raise

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    global agent
    if agent:
        await agent.close()

async def broadcast_log(log_entry: LogEntry):
    """Broadcast log entry to all connected websockets"""
    if websocket_connections:
        message = {
            "type": "log",
            "data": {
                "timestamp": log_entry.timestamp.isoformat(),
                "stage": log_entry.stage,
                "level": log_entry.level,
                "message": log_entry.message,
                "data": log_entry.data
            }
        }
        
        # Send to all connected clients
        disconnected = []
        for websocket in websocket_connections:
            try:
                await websocket.send_text(json.dumps(message))
            except:
                disconnected.append(websocket)
        
        # Remove disconnected clients
        for ws in disconnected:
            websocket_connections.remove(ws)

async def broadcast_stage_update(stage_info: dict):
    """Broadcast stage update to all connected websockets"""
    if websocket_connections:
        message = {
            "type": "stage_update",
            "data": stage_info
        }
        
        # Send to all connected clients
        disconnected = []
        for websocket in websocket_connections:
            try:
                await websocket.send_text(json.dumps(message))
            except:
                disconnected.append(websocket)
        
        # Remove disconnected clients
        for ws in disconnected:
            websocket_connections.remove(ws)

@app.post("/api/workflow/start", response_model=WorkflowResponse)
async def start_workflow(customer_input: CustomerInput):
    """Start a new customer support workflow"""
    global agent, active_workflows
    
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized")
    
    try:
        # Clear previous logs
        agent.clear_logs()
        
        # Add log callback for real-time updates (single callback to prevent duplicates)
        def log_callback(log):
            asyncio.create_task(broadcast_log(log))
        
        def stage_callback(stage_info):
            asyncio.create_task(broadcast_stage_update(stage_info))
        
        agent.add_log_callback(log_callback)
        agent.add_stage_callback(stage_callback)
        
        # Run workflow
        final_state = await agent.run_workflow(customer_input)
        
        # Store the completed workflow
        active_workflows[final_state.workflow_id] = final_state
        
        # Get all logs
        logs = agent.get_logs()
        
        return WorkflowResponse(
            workflow_id=final_state.workflow_id,
            status=final_state.workflow_status,
            current_stage=final_state.current_stage,
            logs=logs,
            final_output=final_state.final_output
        )
    
    except Exception as e:
        logger.error(f"Workflow execution failed: {e}")
        raise HTTPException(status_code=500, detail=f"Workflow execution failed: {str(e)}")

@app.get("/api/workflow/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow_status(workflow_id: str):
    """Get status of a specific workflow"""
    global active_workflows, agent
    
    if workflow_id not in active_workflows:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    workflow_state = active_workflows[workflow_id]
    logs = agent.get_logs() if agent else []
    
    return WorkflowResponse(
        workflow_id=workflow_state.workflow_id,
        status=workflow_state.workflow_status,
        current_stage=workflow_state.current_stage,
        logs=logs,
        final_output=workflow_state.final_output
    )

@app.get("/api/workflows")
async def list_workflows():
    """List all active workflows"""
    global active_workflows
    
    workflows = []
    for workflow_id, state in active_workflows.items():
        workflows.append({
            "workflow_id": workflow_id,
            "customer_name": state.customer_input.customer_name,
            "ticket_id": state.customer_input.ticket_id,
            "status": state.workflow_status,
            "start_time": state.start_time.isoformat() if state.start_time else None,
            "end_time": state.end_time.isoformat() if state.end_time else None
        })
    
    return {"workflows": workflows}

@app.get("/api/config")
async def get_agent_config():
    """Get agent configuration"""
    global agent
    
    if not agent:
        raise HTTPException(status_code=500, detail="Agent not initialized")
    
    return {
        "agent_name": agent.config.get("agent", {}).get("name", "Langie"),
        "stages": agent.config.get("stages", {}),
        "mcp_servers": agent.config.get("mcp_servers", {})
    }

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    await websocket.accept()
    websocket_connections.append(websocket)
    
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        websocket_connections.remove(websocket)

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "agent_initialized": agent is not None,
        "active_workflows": len(active_workflows),
        "websocket_connections": len(websocket_connections),
        "timestamp": datetime.now().isoformat()
    }

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "name": "LangGraph Customer Support Agent API",
        "version": "1.0.0",
        "description": "Backend API for the LangGraph-based customer support workflow agent",
        "endpoints": {
            "start_workflow": "/api/workflow/start",
            "get_workflow": "/api/workflow/{workflow_id}",
            "list_workflows": "/api/workflows",
            "config": "/api/config",
            "health": "/api/health",
            "websocket": "/ws"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)