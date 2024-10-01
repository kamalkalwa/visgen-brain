"""Module for executing actions in the simulation."""

import asyncio
from typing import Dict, Any, List
from utils.logger import logger
from tools.tool_manager import ToolManager
from .data_models import ModuleMessageType, MessageType, PlanGraph
from work_environment.task import Task, TaskStatus
import heapq
from collections import deque

# logger = Logger(__name__, env='dev')

class PlanExecutor:
    def __init__(self, plan_graph: PlanGraph):
        self.plan_graph = plan_graph
        self.execution_order = self.topological_sort()
        self.ready_tasks = []  # Priority queue of tasks ready to be executed
        self.tool_manager = ToolManager()
        logger.info(f"Execution order: {self.execution_order}")

    def topological_sort(self) -> List[str]:
        logger.info(f"Topological sorting... {self.plan_graph.print_graph()}")
        in_degree = {task_id: len(task.dependencies) for task_id, task in self.plan_graph.tasks.items()}
        queue = deque([task_id for task_id, task in self.plan_graph.tasks.items() if in_degree[task_id] == 0])
        result = []

        while queue:
            task_id = queue.popleft()
            result.append(task_id)
            for dependent in self.plan_graph.edges[task_id]:
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)

        if len(result) != len(self.plan_graph.tasks):
            raise ValueError("Graph has a cycle")
        
        logger.info(f"Topological sorting completed: {result}")
        return result

    async def execute_plan(self):
        # Initialize ready_tasks with tasks that have no dependencies
        logger.info(f"Initializing ready_tasks with tasks that have no dependencies")
        for task_id in self.execution_order:
            if not self.plan_graph.tasks[task_id].dependencies:
                heapq.heappush(self.ready_tasks, (self.plan_graph.tasks[task_id].estimated_time.total_seconds(), task_id))

        logger.info(f"Starting execution loop")
        while self.ready_tasks:
            _, task_id = heapq.heappop(self.ready_tasks)
            task = self.plan_graph.tasks[task_id]
            
            # Execute the task
            logger.info(f"Executing task: {task_id} - {task.description}")
            await self.execute_task(task)
            
            # Update dependencies and add newly ready tasks to the queue
            for dependent_id in self.plan_graph.edges[task_id]:
                logger.info(f"Checking dependencies for task: {dependent_id}")
                dependent = self.plan_graph.tasks[dependent_id]
                dependent.dependencies.remove(task_id)
                if not dependent.dependencies:
                    heapq.heappush(self.ready_tasks, (dependent.estimated_time.total_seconds(), dependent_id))
                    logger.info(f"Task {dependent_id} is now ready to execute")

        logger.info("Execution loop completed")

    async def execute_task(self, task: Task):
        # This method would contain the logic to actually execute a task
        # For now, we'll just update the task status
        logger.info(f"Executing task: {task.id} - {task.description}")
        # tool_name = task.tool
        # tool_params = task.params
        for action in task.actions:
            logger.info(f"Executing action: {action}")
            result = await self.execute_action(action)
            logger.info(f"Action result: {result}")
        task.status = TaskStatus.COMPLETED

    async def execute_action(self, action: Dict[str, Any]):
        logger.info(f"Executing action: {action}")
        result = await self.tool_manager.execute_action(action)
        logger.info(f"Action result for : {result}")
        return result

class ExecutionModule:
    """Handles the execution of actions in the simulation."""

    def __init__(self):
        """Initialize the ExecutionModule."""
        self.action_history: List[Dict[str, Any]] = []
        self.tool_manager = ToolManager()
        self.supported_types = ModuleMessageType.EXECUTION[MessageType.TASK]

    async def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process the incoming action data.

        Args:
            data: A dictionary containing action type and data.

        Returns:
            A dictionary with the result of the action execution.

        Raises:
            ValueError: If the action type is unsupported.
        """
        try:
            action_type = data.get('supported_types')
            action_data = data.get('input_data')

            logger.info(f"Executing {action_type} action")

            if action_type not in self.supported_types:
                raise ValueError(f"Unsupported input type: {action_type}")

            if 'plan_graph' in action_data:
                return await self.execute_plan(action_data['plan_graph'])
            else:
                # Handle other types of actions...
                pass

        except Exception as e:
            logger.error(f"Error executing action: {str(e)}")
            raise

    async def execute_plan(self, plan_graph: PlanGraph) -> Dict[str, Any]:
        logger.info(f"Executing plan: {plan_graph.print_graph()}")
        try:
            executor = PlanExecutor(plan_graph)
            await executor.execute_plan()
            return {"status": "success", "message": "Plan executed successfully"}
        except Exception as e:
            logger.error(f"Error executing plan: {str(e)}")
            raise

    async def execute_simple_action(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a simple action."""
        try:
            action = data.get('action')
            parameters = data.get('parameters', {})
            
            # Simulate action execution
            result = f"Executed {action} with parameters {parameters}"
            self.action_history.append({"action": action, "parameters": parameters, "result": result})
            
            return {"result": result, "status": "success"}
        except Exception as e:
            logger.error(f"Error executing simple action: {str(e)}")
            raise

    async def execute_complex_action(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a complex action consisting of multiple simple actions."""
        try:
            actions = data.get('actions', [])
            results = []
        
            for action in actions:
                result = await self.execute_simple_action(action)
                results.append(result)
            
            return {"results": results, "status": "success"}
        except Exception as e:
            logger.error(f"Error executing complex action: {str(e)}")
            raise


    async def execute_tool_action(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute an action using a tool."""
        try:
            tool_name = data.get('tool_name')
            tool_params = data.get('params', {})
            
            result = await self.tool_manager.use_tool(tool_name, **tool_params)
            self.action_history.append({"tool": tool_name, "params": tool_params, "result": result})
            
            return result
        except Exception as e:
            logger.error(f"Error executing tool action: {str(e)}")
            raise

    # async def execute_plan(self, plan: Dict[str, Any]) -> Dict[str, Any]:
    #     """Execute a plan created by the planning module."""
    #     try:
    #         results = []
    #         for step in plan.get("steps", []):
    #             if step["type"] in ["simple_action", "complex_action", "tool_action"]:
    #                 result = await self.process(step)
    #             else:
    #                 logger.warning(f"Unknown step type in plan: {step['type']}")
    #                 continue
    #         results.append(result)
        
    #         return {"results": results, "status": "success"}
    #     except Exception as e:
    #         logger.error(f"Error executing plan: {str(e)}")
    #         raise

execution_module = ExecutionModule()

async def handle_execution_task(data: Dict[str, Any]) -> Dict[str, Any]:
    """Handle an execution task by processing it through the ExecutionModule."""
    return await execution_module.process(data)