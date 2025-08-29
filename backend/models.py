from pydantic import BaseModel, EmailStr, Field
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime
import uuid

class CustomerInput(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    query: str = Field(..., min_length=10, max_length=1000)
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    ticket_id: str = Field(default_factory=lambda: str(uuid.uuid4()))

class StageStatus(BaseModel):
    stage_name: str
    stage_id: int
    status: Literal["pending", "running", "completed", "failed"]
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    abilities_executed: List[str] = []
    mcp_server: str = ""
    output: Dict[str, Any] = {}
    error: Optional[str] = None

class WorkflowState(BaseModel):
    workflow_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    customer_input: CustomerInput
    current_stage: int = 1
    stages_status: Dict[str, StageStatus] = {}
    global_state: Dict[str, Any] = {}
    workflow_status: Literal["pending", "running", "completed", "failed"] = "pending"
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    final_output: Optional[Dict[str, Any]] = None

class LogEntry(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    stage: str
    level: Literal["info", "warning", "error", "debug"] = "info"
    message: str
    data: Dict[str, Any] = {}

class WorkflowResponse(BaseModel):
    workflow_id: str
    status: str
    current_stage: int
    logs: List[LogEntry]
    final_output: Optional[Dict[str, Any]] = None

class AbilityExecution(BaseModel):
    ability_name: str
    input_data: Dict[str, Any]
    output_data: Dict[str, Any] = {}
    execution_time: float = 0.0
    success: bool = True
    error: Optional[str] = None

class MCPResponse(BaseModel):
    success: bool
    data: Dict[str, Any] = {}
    error: Optional[str] = None
    execution_time: float = 0.0

class StageConfig(BaseModel):
    id: int
    name: str
    mode: Literal["deterministic", "non-deterministic"]
    emoji: str
    abilities: List[str]
    mcp_server: str
    description: str
    threshold: Optional[float] = None