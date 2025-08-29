import asyncio
import yaml
import time
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Callable
from langgraph.graph import StateGraph, END
from langchain_core.runnables import RunnableConfig
from models import WorkflowState, CustomerInput, StageStatus, LogEntry, StageConfig
from mcp_client import MCPClient

logger = logging.getLogger(__name__)

class LangGraphAgent:
    """
    Langie - A structured and logical Lang Graph Agent for customer support workflows
    """
    
    def __init__(self, config_path: str):
        self.config = self._load_config(config_path)
        self.mcp_client = MCPClient(self.config.get("mcp_servers", {}))
        self.stages = self._load_stages()
        self.graph = self._build_graph()
        self.logs = []
        self.log_callbacks: List[Callable] = []
        self.stage_callbacks: List[Callable] = []
        self._logged_messages = set()  # Track logged messages to prevent duplicates
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load agent configuration from YAML file"""
        with open(config_path, 'r') as file:
            return yaml.safe_load(file)
    
    def _load_stages(self) -> Dict[str, StageConfig]:
        """Load stage configurations"""
        stages = {}
        for stage_name, stage_config in self.config.get("stages", {}).items():
            stages[stage_name] = StageConfig(**stage_config)
        return stages
    
    def add_log_callback(self, callback: Callable):
        """Add callback for real-time log updates"""
        self.log_callbacks.append(callback)
    
    def add_stage_callback(self, callback: Callable):
        """Add callback for real-time stage updates"""
        self.stage_callbacks.append(callback)
    
    def _notify_stage_update(self, stage_name: str, status: str, stage_id: int):
        """Notify all stage callbacks about stage updates"""
        stage_info = {
            "stage_name": stage_name,
            "stage_id": stage_id,
            "status": status,
            "timestamp": datetime.now().isoformat()
        }
        
        for callback in self.stage_callbacks:
            try:
                callback(stage_info)
            except Exception as e:
                logger.error(f"Error in stage callback: {e}")
    
    def _log(self, stage: str, message: str, level: str = "info", data: Dict[str, Any] = None):
        """Log message with callback notification and duplicate prevention"""
        # Create unique message identifier with timestamp to allow same message at different times
        timestamp = datetime.now().isoformat()
        message_id = f"{stage}:{level}:{hash(message)}"  # Use hash for better uniqueness
        
        # Allow same message after 1 second (to handle legitimate repeated operations)
        current_time = time.time()
        if hasattr(self, '_last_log_times'):
            if message_id in self._last_log_times:
                time_diff = current_time - self._last_log_times[message_id]
                if time_diff < 1.0:  # Skip if logged within last second
                    return
        else:
            self._last_log_times = {}
        
        self._last_log_times[message_id] = current_time
        
        log_entry = LogEntry(
            stage=stage,
            level=level,
            message=message,
            data=data or {}
        )
        self.logs.append(log_entry)
        
        # Also log to Python logger for debugging
        getattr(logger, level.lower(), logger.info)(f"[{stage}] {message}")
        
        # Notify callbacks for real-time updates
        for callback in self.log_callbacks:
            try:
                callback(log_entry)
            except Exception as e:
                logger.error(f"Error in log callback: {e}")

    def clear_logs(self):
        """Clear all logs and logged messages tracker"""
        self.logs = []
        self._logged_messages = set()
        if hasattr(self, '_last_log_times'):
            self._last_log_times = {}
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow"""
        workflow = StateGraph(WorkflowState)
        
        # Add nodes for each stage
        workflow.add_node("intake", self._intake_stage)
        workflow.add_node("understand", self._understand_stage)
        workflow.add_node("prepare", self._prepare_stage)
        workflow.add_node("ask", self._ask_stage)
        workflow.add_node("wait", self._wait_stage)
        workflow.add_node("retrieve", self._retrieve_stage)
        workflow.add_node("decide", self._decide_stage)
        workflow.add_node("update", self._update_stage)
        workflow.add_node("create", self._create_stage)
        workflow.add_node("do", self._do_stage)
        workflow.add_node("complete", self._complete_stage)
        
        # Define the workflow edges
        workflow.set_entry_point("intake")
        workflow.add_edge("intake", "understand")
        workflow.add_edge("understand", "prepare")
        workflow.add_edge("prepare", "ask")
        workflow.add_conditional_edges("ask", self._should_wait, {"wait": "wait", "retrieve": "retrieve"})
        workflow.add_edge("wait", "retrieve")
        workflow.add_edge("retrieve", "decide")
        workflow.add_conditional_edges("decide", self._should_escalate, {"update": "update", "complete": "complete"})
        workflow.add_edge("update", "create")
        workflow.add_edge("create", "do")
        workflow.add_edge("do", "complete")
        workflow.add_edge("complete", END)
        
        return workflow.compile()
    
    async def _execute_stage(self, state: WorkflowState, stage_name: str) -> WorkflowState:
        """Execute a workflow stage with duplicate prevention"""
        stage_config = self.stages.get(stage_name)
        if not stage_config:
            raise ValueError(f"Stage {stage_name} not found in configuration")
        
        # Check if stage is already running or completed
        existing_status = state.stages_status.get(stage_name)
        if existing_status and existing_status.status in ["running", "completed"]:
            self._log(stage_config.name, f"⏭️ Stage {stage_name} already {existing_status.status}, skipping", "info")
            return state
        
        # Update stage status
        stage_status = StageStatus(
            stage_name=stage_config.name,
            stage_id=stage_config.id,
            status="running",
            start_time=datetime.now(),
            mcp_server=stage_config.mcp_server
        )
        state.stages_status[stage_name] = stage_status
        state.current_stage = stage_config.id
        
        # Notify stage update
        self._notify_stage_update(stage_config.name, "running", stage_config.id)
        
        self._log(stage_config.name, f"🏁 Starting {stage_config.emoji} {stage_config.name} stage")
        
        try:
            # Prepare input data for abilities
            input_data = {
                **state.customer_input.model_dump(),
                **state.global_state,
                "workflow_id": state.workflow_id
            }
            
            # Execute abilities based on stage mode
            if stage_config.mode == "deterministic":
                responses = await self.mcp_client.execute_abilities_sequential(
                    stage_config.mcp_server,
                    stage_config.abilities,
                    input_data
                )
            else:
                responses = await self.mcp_client.execute_abilities_dynamic(
                    stage_config.mcp_server,
                    stage_config.abilities,
                    input_data,
                    {"priority": state.customer_input.priority}
                )
            
            # Process responses
            stage_output = {}
            for response in responses:
                if response.success:
                    stage_output.update(response.data)
                    state.global_state.update(response.data)
                else:
                    self._log(stage_config.name, f"❌ Error in ability execution: {response.error}", "error")
            
            # Update stage status
            stage_status.status = "completed"
            stage_status.end_time = datetime.now()
            stage_status.abilities_executed = stage_config.abilities
            stage_status.output = stage_output
            
            # Notify stage completion
            self._notify_stage_update(stage_config.name, "completed", stage_config.id)
            
            self._log(stage_config.name, f"✅ Completed {stage_config.emoji} {stage_config.name} stage", 
                    data={"abilities": stage_config.abilities, "output": stage_output})
            
        except Exception as e:
            stage_status.status = "failed"
            stage_status.end_time = datetime.now()
            stage_status.error = str(e)
            
            # Notify stage failure
            self._notify_stage_update(stage_config.name, "failed", stage_config.id)
            
            self._log(stage_config.name, f"❌ Failed {stage_config.emoji} {stage_config.name} stage: {str(e)}", "error")
            raise
        
        return state
    
    # Stage implementations
    async def _intake_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "intake")
    
    async def _understand_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "understand")
    
    async def _prepare_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "prepare")
    
    async def _ask_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "ask")
    
    async def _wait_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "wait")
    
    async def _retrieve_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "retrieve")
    
    async def _decide_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "decide")
    
    async def _update_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "update")
    
    async def _create_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "create")
    
    async def _do_stage(self, state: WorkflowState) -> WorkflowState:
        return await self._execute_stage(state, "do")
    
    async def _complete_stage(self, state: WorkflowState) -> WorkflowState:
        state = await self._execute_stage(state, "complete")
        # Extract final output
        state.final_output = state.global_state.get("final_output", {})
        state.workflow_status = "completed"
        state.end_time = datetime.now()
        return state
    
    # Conditional logic for workflow routing
    def _should_wait(self, state: WorkflowState) -> str:
        """Determine if we need to wait for customer response"""
        clarification_data = state.global_state.get("clarification_needed", False)
        if clarification_data and clarification_data is True:
            return "wait"
        return "retrieve"
    
    def _should_escalate(self, state: WorkflowState) -> str:
        """Determine if escalation is needed"""
        escalation_data = state.global_state.get("escalate", False)
        if escalation_data:
            # In real scenario, this might route to a different workflow
            self._log("DECIDE", "🚨 Escalation required - routing to completion with escalation flag", "warning")
        return "update" if not escalation_data else "complete"
    
    async def run_workflow(self, customer_input: CustomerInput) -> WorkflowState:
        """Run the complete customer support workflow"""
        # Initialize workflow state
        initial_state = WorkflowState(
            customer_input=customer_input,
            workflow_status="running",
            start_time=datetime.now()
        )
        
        self._log("WORKFLOW", f"🚀 Starting workflow for customer: {customer_input.customer_name}", 
                 data={"ticket_id": customer_input.ticket_id, "priority": customer_input.priority})
        
        try:
            # Execute the workflow
            final_state = await self.graph.ainvoke(initial_state)
            final_state_obj = WorkflowState.model_validate(final_state)

            
            self._log(
                "WORKFLOW",
                f"🎉 Workflow completed successfully!",
                data={
                    "workflow_id": final_state_obj.workflow_id,
                    "total_stages": len(final_state_obj.stages_status)
                }
            )
            return final_state_obj
            
        except Exception as e:
            self._log("WORKFLOW", f"💥 Workflow failed: {str(e)}", "error")
            initial_state.workflow_status = "failed"
            initial_state.end_time = datetime.now()
            raise
    
    def get_logs(self) -> List[LogEntry]:
        """Get all workflow logs"""
        return self.logs
    
    def clear_logs(self):
        """Clear all logs and logged messages tracker"""
        self.logs = []
        self._logged_messages = set()
    
    async def close(self):
        """Cleanup resources"""
        await self.mcp_client.close()