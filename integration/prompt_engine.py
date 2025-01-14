import os
from dotenv import load_dotenv
load_dotenv()
from utils.gemini import gemini_api_wrapper_json
from integration.data_models import Modality, ToolsAvailable

planner_llm = gemini_api_wrapper_json

plan_prompt = lambda data: f"""You are a precise planning assistant that creates plans for tasks. Be deterministic, not probabilistic, and avoid hallucinations. Create a concise, detailed plan for the following task, breaking it down into atomic tasks. Review the result to ensure it is optimized, correct, and executable.

An atomic task is an indivisible unit of work that can be completed using a single tool. The task can be done in one action or multiple actions that can be completed using a single tool. If the task can be done in one action, provide the action, description, modality (only from enum: ({' | '.join(Modality.__members__.keys())})), tool from enum: ({' | '.join(ToolsAvailable.__members__.keys())}), and parameters in the 'actions' field. If the task can be done in multiple actions, provide a list of actions, descriptions, modalities, tools, and parameters in the 'actions' field.

For each atomic task, provide:
1. A unique task ID
2. A concise description that includes context from previous tasks if relevant
3. Estimated duration (in minutes)
4. Actions (list of actions that are part of the task)
5. Dependencies (list of task IDs that must be completed before this task)

**Important Execution Guidelines:**
- **Serial Execution:** If a task depends on other tasks (specified in the 'dependencies' field), it must be executed **after** those tasks have been completed.
- **Parallel Execution:** Tasks that have **no dependencies** (other than their parent task) can be executed in parallel with other such tasks.
- **Parent-Child Relationship:** All tasks are considered to be subtasks of the main task unless otherwise specified.

Task description: {data['description']}
Additional task details: {data}

The plan should be in the following JSON format with root key as 'plan' and value as a list of tasks:

{{
    "plan": [
        {{
            "task_id": "1",
            "description": "Task description with context",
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
        // Additional tasks...
    ]
}}

Important guidelines:
1. Ensure each task description includes context from previous tasks if relevant.
2. Make sure actions within a task are coherent and build upon each other.
3. Use clear, specific language that maintains continuity throughout the plan.
4. Include relevant details from previous tasks in subsequent task descriptions.
5. Ensure that when read in sequence, the tasks form a cohesive and logical plan.
6. If there are no dependencies, leave the 'dependencies' field as an empty list.

Return only the plan JSON object, no additional data is needed, just the plan.
"""