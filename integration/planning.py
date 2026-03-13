"""Module for implementing planning capabilities in the AI system."""

from __future__ import annotations

from typing import Dict, Any, List
from utils.logger import logger
from .data_models import ModuleMessageType, MessageType, PlanGraph, AtomicTask, Priority, Status, ToolsAvailable, Modality
import dotenv
from datetime import timedelta
from utils.gemini import gemini_api_wrapper, gemini_api_wrapper_json
from integration.neuron_graph import NeuronAgent
dotenv.load_dotenv()


def build_planning_prompt(
    task_description: str,
    task_data: Dict[str, Any],
    modality_keys: List[str],
    tool_keys: List[str],
    mode: str = "plan",
    plan_data: Any = None,
) -> str:
    """Single source of truth for planning prompts.

    Args:
        task_description: The task to plan for.
        task_data: Additional task details dict.
        modality_keys: List of modality enum member names.
        tool_keys: List of tool enum member names.
        mode: "plan" for initial planning, "review" for plan validation.
        plan_data: The plan to review (required when mode is "review").
    """
    preamble = (
        "You are a precise planning assistant that creates plans for tasks. "
        "Be deterministic, not probabilistic, and avoid hallucinations. "
        "Create a concise, detailed plan for the following task, breaking it "
        "down into atomic tasks. Review the result to ensure it is optimized, "
        "correct, and executable."
    )

    if mode == "review":
        preamble += (
            f" Review the plan and make sure it is optimised, correct and "
            f"executable. plan: {plan_data}"
        )

    body = f"""{preamble}

                    An atomic task is an indivisible unit of work that can be completed using a single tool.
                    The task can be done in one action or multiple actions that can be completed using a single tool.
                    If the task can be done in one action, provide the action, description, modality (only from enum: ({' | '.join(modality_keys)})), tool from enum: ({' | '.join(tool_keys)}), and parameters in the 'actions' field.
                    If the task can be done in multiple actions, provide a list of actions, descriptions, modalities, tools, and parameters in the 'actions' field.

                    For each atomic task, provide:
                    1. A unique task ID
                    2. A concise description that includes context from previous tasks if relevant
                    3. Estimated duration (in minutes)
                    4. Micro actions (list of actions that are part of the task)
                    5. Any dependencies (list of task IDs that must be completed before this task)

                    Task description: {task_description}
                    Additional task details: {task_data}

                    The plan should be in the following JSON format with root key as 'plan' and value as a list of tasks:

                    {{
                        "task_id": "1",
                        "description": "Task 1 description with context",
                        "estimated_duration": "10",
                        "actions": [
                            {{
                                "action": "action_name",
                                "description": "Detailed action description with context",
                                "modality": "MODALITY_ENUM",
                                "tool": "TOOL_ENUM",
                                "parameters": {{
                                    "param1": "value1",
                                    "param2": "value2"
                                }}
                            }}
                        ],
                        "dependencies": []
                    }}

                    Important guidelines:
                    1. Ensure each task description includes context from previous tasks if relevant.
                    2. Make sure actions within a task are coherent and build upon each other.
                    3. Use clear, specific language that maintains continuity throughout the plan.
                    4. Include relevant details from previous tasks in subsequent task descriptions.
                    5. Ensure that when read in sequence, the tasks form a cohesive and logical plan.
                    6. If there are no dependencies, leave that field as an empty list.

                    Return only the plan JSON object, no additional data is needed, just the plan.
                    """
    return body


class PlanningModule:
    """Implements planning capabilities for the AI system."""

    def __init__(self):
        """Initialize the PlanningModule."""
        self.plan_history: List[Dict[str, Any]] = []
        self.supported_types = ModuleMessageType.PLANNING[MessageType.TASK]

    async def process(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process input data and create a plan.

        Args:
            data: A dictionary containing input data and context.

        Returns:
            A dictionary containing the planning results.

        Raises:
            ValueError: If an unsupported planning type is provided.
        """
        try:
            logger.info(f"Processing planning request: {data}")

            neuron_agent = NeuronAgent()
            logger.info(f"Calling neuron agent to plan and execute")
            del data['input_data']
            atomic_task = AtomicTask(**data)
            plan_graph = await neuron_agent.plan_and_execute(atomic_task)

            return plan_graph
        except Exception as e:
            logger.error(f"Error processing planning request: {str(e)}")
            raise
 
    def decide_plan(self, data: Dict[str, Any]) -> str:
        """
        Decide which plan to use based on the input data.

        Args:
            data: A dictionary containing input data.

        Returns:
            A string representing the selected plan type.
        """
        try:
            if 'complexity' in data and data['complexity'] > 5:
                return 'complex_plan'
            else:
                return 'simple_plan'
        except Exception as e:
            logger.error(f"Error deciding on the plan: {str(e)}")
            raise

    async def determine_tools(self, plan: str, data: Dict[str, Any]) -> List[str]:
        """
        Determine the tools needed for the selected plan.

        Args:
            plan_type: The type of plan to be executed.
            data: The input data for context.

        Returns:
            A list of tools required for the plan.
        """
        try:
            prompt = f"You are a planning module. You are given a plan and you need to determine the tools needed for the each step in the plan. Return the result in a dictionary with the following keys: 'result', 'confidence'. plan: {plan} and additional plan details: {data}"
            result = await gemini_api_wrapper(prompt)
            logger.info(f"Gemini API response: {result}")
            return result
        except Exception as e:
            logger.error(f"Error determining the tools: {str(e)}")
            raise

    async def create_plan(self, data: Dict[str, Any]) -> PlanGraph:
        logger.info(f"Creating plan for task: {data['description']}")
        try:
            modality_keys = list(Modality.__members__.keys())
            tool_keys = list(ToolsAvailable.__members__.keys())

            prompt = build_planning_prompt(
                task_description=data['description'],
                task_data=data,
                modality_keys=modality_keys,
                tool_keys=tool_keys,
                mode="plan",
            )

            try:
                response = await gemini_api_wrapper_json(prompt)
                logger.info(f"Gemini API response: {response}")
                plan_data = response
                logger.debug(f"Plan data: {plan_data}")
            except Exception as e:
                logger.error(f"Error in Gemini API wrapper: {str(e)}")
                raise

            review_prompt = build_planning_prompt(
                task_description=data['description'],
                task_data=data,
                modality_keys=modality_keys,
                tool_keys=tool_keys,
                mode="review",
                plan_data=plan_data,
            )

            try:
                review_response = await gemini_api_wrapper_json(review_prompt)
                logger.info(f"Gemini API response: {review_response}")
                plan_data_json = review_response
                logger.debug(f"Refined plan data: {plan_data_json}")
            except Exception as e:
                logger.error(f"Error in Gemini API wrapper: {str(e)}")
                raise

            plan_graph = PlanGraph()
            if 'plan' not in plan_data_json:
                tasks = plan_data_json
            else:
                tasks = plan_data_json['plan']
            logger.debug(f"Tasks: {tasks}")
            for task in tasks:
                atomic_task = AtomicTask(
                    id=task['task_id'],
                    description=task['description'],
                    estimated_time=timedelta(minutes=int(task['estimated_duration'])),
                    actions=task.get('actions', []),  # Ensure actions is retrieved correctly
                    type=MessageType.TASK.value,  # Add the type field here
                    status=Status.PENDING,
                    priority=Priority.MEDIUM,  # Default priority, can be adjusted if needed
                    data={'dependencies': task.get('dependencies', [])}  # Ensure dependencies is retrieved correctly
                )
                logger.debug(f"Atomic task: {atomic_task}")
                plan_graph.add_task(atomic_task)
                logger.debug(f"Plan graph: {plan_graph.print_graph()}")
                for dep in task.get('dependencies', []):
                    plan_graph.add_dependency(task['task_id'], dep)
            
            logger.info(f"Plan graph: {plan_graph.draw_graph()}")
            return plan_graph
        except Exception as e:
            logger.error(f"Error creating the plan: {str(e)}")
            raise


    async def create_simple_plan(self, data: Dict[str, Any], tools: List[str]) -> Dict[str, Any]:
        """
        Create a simple plan.

        Args:
            data: A dictionary containing plan details.
            tools: The tools required for the plan.

        Returns:
            A dictionary with the result of the plan creation.
        """
        try:
            action = data.get('action')
            parameters = data.get('parameters', {})
            
            # Simulate plan creation
            result = f"Created simple plan for {action} with parameters {parameters} using tools {tools}"
            self.plan_history.append({"action": action, "parameters": parameters, "result": result})

            return {"result": result, "status": "success"}
        except Exception as e:
            logger.error(f"Error creating the simple plan: {str(e)}")
            raise

    async def create_complex_plan(self, data: Dict[str, Any], tools: List[str]) -> Dict[str, Any]:
        """
        Create a complex plan consisting of multiple simple plans.

        Args:
            data: A dictionary containing a list of actions to plan.
            tools: The tools required for the plan.

        Returns:
            A dictionary with the results of all created plans.
        """
        try:
            actions = data.get('actions', [])
            results = []
            
            for action in actions:
                result = await self.create_simple_plan(action, tools)
                results.append(result)
        
            return {"results": results, "status": "success"}
        except Exception as e:
            logger.error(f"Error creating the complex plan: {str(e)}")
            raise


planning_module = PlanningModule()


async def handle_planning_task(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handle a planning task by processing it through the PlanningModule.

    Args:
        data: The input data for the planning task.

    Returns:
        The result of processing the planning task.
    """
    return await planning_module.process(data)
