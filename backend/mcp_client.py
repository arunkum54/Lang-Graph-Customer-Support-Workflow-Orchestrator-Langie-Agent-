import httpx
import asyncio
import time
import logging
from typing import Dict, Any, List
from models import MCPResponse, AbilityExecution

logger = logging.getLogger(__name__)

class MCPClient:
    def __init__(self, server_configs: Dict[str, Dict[str, Any]]):
        self.server_configs = server_configs
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def execute_ability(self, server_name: str, ability_name: str, input_data: Dict[str, Any]) -> MCPResponse:
        """Execute an ability on the specified MCP server"""
        start_time = time.time()
        
        try:
            # Mock implementation for demonstration
            # In real implementation, this would call actual MCP servers
            result = await self._mock_ability_execution(server_name, ability_name, input_data)
            execution_time = time.time() - start_time
            
            logger.info(f"Executed ability '{ability_name}' on {server_name} server in {execution_time:.2f}s")
            
            return MCPResponse(
                success=True,
                data=result,
                execution_time=execution_time
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"Failed to execute ability '{ability_name}' on {server_name}: {str(e)}")
            
            return MCPResponse(
                success=False,
                error=str(e),
                execution_time=execution_time
            )
    
    async def execute_abilities_sequential(self, server_name: str, abilities: List[str], input_data: Dict[str, Any]) -> List[MCPResponse]:
        """Execute abilities sequentially on the specified server"""
        responses = []
        current_data = input_data.copy()
        
        for ability in abilities:
            response = await self.execute_ability(server_name, ability, current_data)
            responses.append(response)
            
            # Pass output as input to next ability
            if response.success:
                current_data.update(response.data)
        
        return responses
    
    async def execute_abilities_dynamic(self, server_name: str, abilities: List[str], input_data: Dict[str, Any], context: Dict[str, Any]) -> List[MCPResponse]:
        """Execute abilities dynamically based on context"""
        responses = []
        
        # Dynamic selection based on context
        selected_abilities = self._select_abilities_dynamically(abilities, context)
        
        for ability in selected_abilities:
            response = await self.execute_ability(server_name, ability, input_data)
            responses.append(response)
            
            if response.success:
                input_data.update(response.data)
        
        return responses
    
    def _select_abilities_dynamically(self, abilities: List[str], context: Dict[str, Any]) -> List[str]:
        """Select abilities to execute based on context"""
        # Mock dynamic selection logic
        priority = context.get("priority", "medium")
        
        if priority == "critical":
            return abilities  # Execute all abilities for critical issues
        elif priority == "high":
            return abilities[:2] if len(abilities) > 2 else abilities
        else:
            return [abilities[0]] if abilities else []
    
    async def _mock_ability_execution(self, server_name: str, ability_name: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Mock ability execution for demonstration purposes"""
        # Simulate network delay
        await asyncio.sleep(0.1)
        
        # Mock responses based on ability type
        mock_responses = {
            # INTAKE stage
            "accept_payload": {
                "validated": True,
                "ticket_id": input_data.get("ticket_id"),
                "timestamp": time.time()
            },
            
            # UNDERSTAND stage
            "parse_request_text": {
                "parsed_text": input_data.get("query", ""),
                "language": "en",
                "sentiment": "neutral",
                "keywords": ["support", "help", "issue"]
            },
            "extract_entities": {
                "entities": {
                    "customer": input_data.get("customer_name"),
                    "email": input_data.get("email"),
                    "issue_type": "technical",
                    "product": "software"
                }
            },
            
            # PREPARE stage
            "normalize_fields": {
                "normalized_data": {
                    "customer_name": input_data.get("customer_name", "").title(),
                    "email": input_data.get("email", "").lower(),
                    "priority": input_data.get("priority", "medium")
                }
            },
            "enrich_records": {
                "customer_profile": {
                    "tier": "premium",
                    "history_count": 5,
                    "satisfaction_score": 4.2
                }
            },
            "add_flags_calculations": {
                "flags": {
                    "vip_customer": True,
                    "escalation_needed": False,
                    "auto_resolve": False
                }
            },
            
            # ASK stage
            "clarify_question": {
                "clarification_needed": False,
                "questions": [],
                "confidence_score": 0.85
            },
            
            # WAIT stage
            "extract_answer": {
                "answers": {},
                "complete": True
            },
            "store_answer": {
                "stored": True,
                "answer_id": "ans_" + str(int(time.time()))
            },
            
            # RETRIEVE stage
            "knowledge_base_search": {
                "results": [
                    {"id": "kb_001", "title": "Common Issue Resolution", "relevance": 0.9},
                    {"id": "kb_002", "title": "Technical Troubleshooting", "relevance": 0.7}
                ],
                "total_results": 2
            },
            "store_data": {
                "stored": True,
                "data_id": "data_" + str(int(time.time()))
            },
            
            # DECIDE stage
            "solution_evaluation": {
                "solutions": [
                    {"id": "sol_001", "score": 95, "type": "automated"},
                    {"id": "sol_002", "score": 87, "type": "manual"}
                ],
                "recommended_solution": "sol_001"
            },
            "escalation_decision": {
                "escalate": False,
                "reason": "solution_found",
                "escalation_level": None
            },
            "update_payload": {
                "updated": True,
                "solution_id": "sol_001"
            },
            
            # UPDATE stage
            "update_ticket": {
                "ticket_updated": True,
                "status": "resolved",
                "resolution_time": 15.5
            },
            "close_ticket": {
                "ticket_closed": True,
                "closure_time": time.time()
            },
            
            # CREATE stage
            "response_generation": {
                "response": f"Dear {input_data.get('customer_name', 'Customer')}, thank you for contacting support. We have resolved your issue regarding: {input_data.get('query', 'your request')}. If you have any further questions, please don't hesitate to contact us.",
                "response_type": "resolution",
                "language": "en"
            },
            
            # DO stage
            "execute_api_calls": {
                "api_calls": [
                    {"endpoint": "/update_crm", "status": "success"},
                    {"endpoint": "/billing_update", "status": "success"}
                ]
            },
            "trigger_notifications": {
                "notifications": [
                    {"type": "email", "recipient": input_data.get("email"), "status": "sent"},
                    {"type": "sms", "status": "skipped"}
                ]
            },
            
            # COMPLETE stage
            # Instead of hardcoding "automated", use the solution_id from input_data
            "output_payload": {
                "final_output": {
                    "workflow_id": input_data.get("workflow_id"),
                    "ticket_id": input_data.get("ticket_id"),
                    "status": "completed",
                    "resolution": input_data.get("solution_type", "automated"),  # Use DECIDE stage result
                    "customer_satisfied": True,
                    "completion_time": time.time()
                }
            }

        }
        
        return mock_responses.get(ability_name, {"result": f"Executed {ability_name} successfully"})
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()