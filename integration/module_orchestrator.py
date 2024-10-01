import asyncio
from typing import Dict, Any, List, TYPE_CHECKING
import aio_pika
import json
from pydantic import BaseModel, validator
from utils.logger import logger
from .knowledge import KnowledgeModule
from .learning import LearningModule
from .reasoning import ReasoningModule
from .perception import PerceptionModule
from .planning import PlanningModule
from .memory import MemoryModule
from .execution import ExecutionModule
from tools.tool_manager import ToolManager
from .data_models import InterModuleMessage, Status, MessageType, Priority, ModuleMessageType
from datetime import datetime
import uuid
from python.helpers.dirty_json import DirtyJson

if TYPE_CHECKING:
    from work_environment.task import Task

# logger = Logger(__name__, env='dev')  # or 'prod' for production

class ModuleOrchestrator:
    """Orchestrates the interaction between different modules in the system."""

    def __init__(self, env: str = 'dev'):
        """Initialize the ModuleOrchestrator."""
        self.message_bus: aio_pika.Connection | None = None
        # self.logger = Logger(__name__, env)
        self.logger = logger
        self.module_queues: Dict[str, aio_pika.Queue] = {}
        self.modules = {
            "knowledge": KnowledgeModule(),
            "learning": LearningModule(),
            "reasoning": ReasoningModule(),
            "planning": PlanningModule(),
            "perception": PerceptionModule(),
            "memory": MemoryModule(),
            "execution": ExecutionModule()
        }
        self.tool_manager = ToolManager()

    async def initialize(self) -> None:
        """Initialize the message bus and set up module queues."""
        try:
            self.message_bus = await aio_pika.connect_robust("amqp://guest:guest@localhost/")
            self.logger.info("Successfully connected to RabbitMQ")
            
            for module_name in self.modules.keys():
                await self.setup_module_queue(module_name)
            
        except Exception as e:
            self.logger.error(f"Failed to connect to RabbitMQ: {e}")
            raise

    async def setup_module_queue(self, module_name: str) -> None:
        """Set up a queue for a specific module."""
        try:
            if self.message_bus is None:
                raise RuntimeError("Message bus not initialized")
            channel = await self.message_bus.channel()
            queue = await channel.declare_queue(module_name)
            self.module_queues[module_name] = queue
            self.logger.info(f"Set up queue for module: {module_name}")
        except Exception as e:
            self.logger.error(f"Failed to set up queue for module: {module_name}: {e}")
            raise

    # async def process_task(self, task_input: 'Task', context: Dict[str, Any] = {}) -> Dict[str, Any]:
    #     try:
    #         self.logger.info(f"Processing task: {task_input.to_dict()}...")
            
    #         self.logger.info(f"Task input: {task_input.to_dict()}")
    #         # Create InterModuleMessage
    #         try:
    #             message = InterModuleMessage(
    #                 id=str(uuid.uuid4()),  # Ensure a unique ID
    #                 type="task",  # Set the type
    #                 description=task_input.description,
    #                 status=Status.PENDING,  # Set to a default or task_input.status
    #                 created_at=datetime.utcnow(),
    #                 updated_at=datetime.utcnow(),
    #                 priority=Priority.MEDIUM,  # Ensure this is a Priority enum
    #                 data=task_input.data,  # Populate as needed
    #                 parameters=task_input.parameters,  # Populate as needed
    #                 context=task_input.context,  # Pass the context
    #                 metadata=task_input.metadata,  # Populate as needed
    #                 assigned_to=task_input.assigned_to,  # Ensure this is a string
    #                 deadline=task_input.deadline,  # Ensure this is a datetime or None
    #                 estimated_time=task_input.estimated_time,  # Ensure this is a timedelta or None
    #                 actual_time=task_input.actual_time,  # Ensure this is a timedelta or None
    #                 dependencies=task_input.dependencies,  # Ensure this is a set or None
    #             )
    #         except Exception as e:
    #             self.logger.error(f"Error creating InterModuleMessage: {e}")
    #             raise

    #         self.logger.debug(f"Created InterModuleMessage: {message.to_json()}")

    #         # Initial processing
    #         try:
    #             self.logger.info(f"Starting perception processing... {message.to_json()}")
    #             perception_result = await self.modules["perception"].process({
    #                 **json.loads(message.to_json()),  # Parse string to dict if necessary
    #                 "supported_types": "process_textual_input",
    #                 "source": "orchestrator",
    #                 "destination": "perception",
    #                 "input_data": f"you are the perception layer. {task_input.description}",
    #             })
    #             self.logger.debug(f"Perception result: {perception_result} message: {message.to_json()}")
    #         except Exception as e:
    #             self.logger.error(f"Error during perception processing: {e}")
    #             raise

    #         self.logger.info("Starting memory processing...")
    #         try:
    #             memory_result = await self.modules["memory"].process({
    #                 **json.loads(message.to_json()),  # Parse string to dict if necessary
    #                 "supported_types": "store_memory",
    #                 "source": "orchestrator",
    #                 "destination": "memory",
    #                 "input_data": f"you are the memory layer. {task_input.description}",
    #             })
    #             self.logger.debug(f"Memory result: {memory_result}")
    #         except Exception as e:
    #             self.logger.error(f"Error during memory processing: {e}")
    #             raise

    #         # Reasoning
    #         self.logger.info(f"Creating reasoning input... {task_input.to_json()}")
    #         try:
    #             reasoning_input = InterModuleMessage(
    #                 **{k: v for k, v in json.loads(message.to_json()).items() if k != 'metadata'},  # Exclude 'metadata'
    #                 metadata=DirtyJson.safe_merge_json(task_input.metadata, perception_result, memory_result)  # Merge all metadata into one object
    #                 # metadata={  # Merge all metadata into one object
    #                 #     **task_input.metadata,  # Include task_input metadata
    #                 #     **perception_result,  # Include perception result metadata
    #                 #     **memory_result  # Include memory result metadata
    #                 # }
    #             )
    #             self.logger.debug(f"Reasoning input: {reasoning_input.to_json()}")
    #         except Exception as e:
    #             self.logger.error(f"Error creating reasoning input: {e}")
    #             raise

    #         self.logger.info("Starting reasoning processing...")
    #         try:
    #             reasoning_result = await self.modules["reasoning"].process({
    #                 **json.loads(reasoning_input.to_json()),  # Parse string to dict if necessary
    #                 "supported_types": "task_processing",
    #                 "source": "orchestrator",
    #                 "destination": "reasoning",
    #                 "context": DirtyJson.safe_merge_json(task_input.context, perception_result, memory_result),
    #                 "input_data": f"You are the reasoning layer. Process the task. {task_input.description}",
    #             })
    #             self.logger.debug(f"Reasoning result: {reasoning_result}")
    #         except Exception as e:
    #             self.logger.error(f"Error during reasoning processing: {e}")
    #             raise

    #         self.logger.info("Creating planning input...")
    #         try:
    #             planning_input = InterModuleMessage(
    #                 **{k: v for k, v in json.loads(message.to_json()).items() if k != 'metadata'},  # Exclude 'metadata'
    #                 metadata=DirtyJson.safe_merge_json(task_input.metadata, perception_result, memory_result, reasoning_result)
    #                 # metadata={  
    #                 #     **task_input.metadata,  # Include task_input metadata
    #                 #     **perception_result,  # Include perception result metadata
    #                 #     **memory_result,  # Include memory result metadata
    #                 #     **reasoning_result  # Include reasoning result metadata
    #                 # }
    #             )
    #             self.logger.debug(f"Planning input: {planning_input.to_json()}")
    #         except Exception as e:
    #             self.logger.error(f"Error creating planning input: {e}")
    #             raise

    #         self.logger.info("Starting planning processing...")
    #         try:
    #             planning_result = await self.modules["planning"].process({
    #                 **json.loads(planning_input.to_json()),  # Parse string to dict if necessary
    #                 "supported_types": "create_plan",
    #                 "source": "orchestrator",
    #                 "destination": "planning",
    #                 "context": DirtyJson.safe_merge_json(task_input.context, reasoning_result, perception_result, memory_result),
    #                 "input_data": f"You are the planning layer. Create a plan for the task. {task_input.description}",
    #             })
    #             self.logger.debug(f"Planning result: {planning_result}")
    #         except Exception as e:
    #             self.logger.error(f"Error during planning processing: {e}")
    #             raise

    #         self.logger.info("Creating execution input...")
    #         try:
    #             execution_input = InterModuleMessage(
    #                 **{k: v for k, v in json.loads(message.to_json()).items() if k != 'metadata'},  # Exclude 'metadata'
    #                 metadata=DirtyJson.safe_merge_json(task_context: task_input.context, planning_module: planning_result, reasoning_module: reasoning_result, perception_module: perception_result, memory_module: memory_result)
    #                 # metadata={
    #                 #     **task_input.metadata, 
    #                 #     **planning_result, 
    #                 #     **reasoning_result, 
    #                 #     **perception_result, 
    #                 #     **memory_result
    #                 # }
    #             )
    #             self.logger.debug(f"Execution input: {execution_input.to_json()}")
    #         except Exception as e:
    #             self.logger.error(f"Error creating execution input: {e}")
    #             raise

    #         # Execute the plan
    #         self.logger.info("Executing the plan...")
    #         try:
    #             execution_result = await self.modules["execution"].execute_plan({
    #                 **json.loads(execution_input.to_json()),  # Parse string to dict if necessary
    #                 "supported_types": "task_execution",
    #                 "source": "orchestrator",
    #                 "destination": "reasoning",
    #                 "input_data": f"You are the execution layer. Execute the plan. {task_input.description}",
    #                 "context": DirtyJson.safe_merge_json(task_context: task_input.context, planning_module: planning_result, reasoning_module: reasoning_result, perception_module: perception_result, memory_module: memory_result),
    #             })
    #             self.logger.debug(f"Execution result: {execution_result}")
    #         except Exception as e:
    #             self.logger.error(f"Error during execution: {e}")
    #             raise

    #         # Synthesize final result
    #         self.logger.info("Synthesizing final results...")
    #         try:
    #             final_result = await self.modules["reasoning"].synthesize_results(execution_result["results"])
    #             self.logger.debug(f"Final result: {final_result}")
    #         except Exception as e:
    #             self.logger.error(f"Error synthesizing final results: {e}")
    #             raise

    #         # Update learning module
    #         self.logger.info("Updating learning module...")
    #         try:
    #             await self.modules["learning"].continuous_learning(task_input.dict(), final_result)
    #         except Exception as e:
    #             self.logger.error(f"Error updating learning module: {e}")
    #             raise

    #         self.logger.info("Task processing completed.")
    #         return final_result
    #     except Exception as e:
    #         self.logger.error(f"Failed to process task: {e}")
    #         raise

    async def process_task(self, task_input: 'Task', context: Dict[str, Any] = {}) -> Dict[str, Any]:
        try:
            self.logger.info(f"Processing task: {task_input.to_dict()}...")
            
            # Create InterModuleMessage
            try:
                message = InterModuleMessage(
                    id=str(uuid.uuid4()),
                    type="task",
                    description=task_input.description,
                    status=Status.PENDING,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                    priority=Priority.MEDIUM,
                    data=task_input.data,
                    parameters=task_input.parameters,
                    context=task_input.context,
                    metadata={},  # Initialize empty metadata
                    assigned_to=task_input.assigned_to,
                    deadline=task_input.deadline,
                    estimated_time=task_input.estimated_time,
                    actual_time=task_input.actual_time,
                    dependencies=task_input.dependencies,
                )
            except Exception as e:
                self.logger.error(f"Error creating InterModuleMessage: {e}")
                raise

            self.logger.debug(f"Created InterModuleMessage: {message.to_json()}")

            # Function to process modules
            async def process_module(module_name: str, supported_types: str, input_data: str):
                try:
                    self.logger.info(f"Starting {module_name} processing... {message.to_json()}")
                    result = await self.modules[module_name].process({
                        **{k: v for k, v in json.loads(message.to_json()).items() if k != 'context'} | {
                        "supported_types": supported_types,
                        "source": "orchestrator",
                        "destination": module_name,
                        "input_data": input_data,
                        }
                    })
                    self.logger.debug(f"{module_name.capitalize()} type: {type(result)} result: {result}")
                    if type(result) == dict:
                        message.context = DirtyJson.safe_merge_json(message.context, {module_name: result})
                    # message.metadata = DirtyJson.safe_merge_json(message.metadata, {module_name: result})
                    return result
                except Exception as e:
                    self.logger.error(f"Error during {module_name} processing: {e}")
                    raise

            # Process perception and memory
            logger.info(f"Processing perception...")
            await process_module("perception", "process_textual_input", f"you are the perception layer. {task_input.description}")
            logger.info(f"Processing memory...")
            await process_module("memory", "store_memory", f"you are the memory layer. {task_input.description}")

            # Reasoning
            logger.info(f"Processing reasoning...")
            await process_module("reasoning", "task_processing", f"You are the reasoning layer. Process the task. {task_input.description}")

            # Planning
            logger.info(f"Processing planning...")
            planning_result = await process_module("planning", "create_plan", f"You are the planning layer. Create a plan for the task. {task_input.description}")

            # Execute the plan
            logger.info(f"Processing execution... {planning_result.print_graph()}")
            # await process_module("execution", "task_execution", f"You are the execution layer. Execute the plan. {task_input.description}")
            await self.modules["execution"].execute_plan(planning_result)

            # Synthesize final result
            self.logger.info("Synthesizing final results...")


            # Synthesize final result
            self.logger.info("Synthesizing final results...")
            try:
                final_result = await self.modules["reasoning"].synthesize_results(execution_result["results"])
                self.logger.debug(f"Final result: {final_result}")
            except Exception as e:
                self.logger.error(f"Error synthesizing final results: {e}")
                raise

            # Update learning module
            self.logger.info("Updating learning module...")
            try:
                await self.modules["learning"].continuous_learning(task_input.dict(), final_result)
            except Exception as e:
                self.logger.error(f"Error updating learning module: {e}")
                raise

            self.logger.info("Task processing completed.")
            return final_result
        except Exception as e:
            self.logger.error(f"Failed to process task: {e}")
            raise

    def get_module_status(self) -> Dict[str, str]:
        """Get the status of all modules."""
        try:
            return {name: "Running" for name in self.modules.keys()}
        except Exception as e:
            self.logger.error(f"Failed to get module status: {e}")
            raise

    async def run(self) -> None:
        """Run the ModuleOrchestrator."""
        await self.initialize()
        try:
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            self.logger.info("ModuleOrchestrator is shutting down")
            if self.message_bus:
                await self.message_bus.close()
            self.logger.info("ModuleOrchestrator shut down complete")


orchestrator = ModuleOrchestrator()