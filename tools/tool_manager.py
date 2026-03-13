import asyncio
import os
from typing import Dict, Any, List, Optional, Callable
from enum import Enum
from pydantic import BaseModel, ValidationError
from importlib import import_module
from utils.logger import logger
import openai
import json
import re
from utils.gemini import gemini_api_wrapper, gemini_api_wrapper_json

class ToolsMapping(Enum):
    web_browser = "WebBrowser"
    desktop = "Desktop"
    file = "File"
    chatgpt = "ChatGPT"
    database = "Database"
    email = "Email"
    social_media = "SocialMedia"
    data_analysis = "DataAnalysis"
    voice = "Voice"
    # web = "Web"
    # ANTHROPIC = "AnthropicTool"
    # GEMINI = "GeminiTool"
    # OTHER = "OtherTool"

class ActionParameter(BaseModel):
    name: str
    type: str
    value: Any

class Action(BaseModel):
    tool: str
    action: str
    description: str
    # parameters: Optional[List[ActionParameter]] = None
    parameters: Optional[Any] = None

class AtomicAction(BaseModel):
    tool: str
    action: str
    description: str
    parameters: Optional[Dict[str, Any]] = None

class ComplexAction(BaseModel):
    description: str
    atomic_actions: List[AtomicAction]

class ToolRegistry:
    def __init__(self):
        self.tools: Dict[str, Dict[str, Callable]] = {}

    def register_tool(self, name: str, module_path: str, methods: List[str]):
        logger.info(f"Registering tool: {name}")
        try:
            self.tools[name] = {
                "module_path": module_path,
                "methods": methods,
                "instance": None
            }
            logger.info(f"Tool registered: {name}")
        except Exception as e:
            logger.error(f"Failed to register tool {name}: {str(e)}")

    def get_tool_method(self, tool_name: str, method_name: str) -> Optional[Callable]:
        logger.info(f"Getting tool method: {tool_name}, {method_name}")
        try:
            logger.debug(f"tool name: {tool_name}")
            logger.debug(f"tool info: {self.tools}")
            tool_enum = ToolsMapping[tool_name.lower()]
            logger.debug(f"tool enum: {tool_enum}")
            tool_info = self.tools.get(tool_enum.name)
            if not tool_info:
                logger.warning(f"Tool {tool_name} not found.")
                return None

            logger.debug(f"Tool info: {tool_info}")
            if not tool_info["instance"]:
                try:
                    module = import_module(tool_info["module_path"])
                    tool_class = getattr(module, tool_enum.value)
                    tool_info["instance"] = tool_class()
                except Exception as e:
                    logger.error(f"Failed to instantiate tool {tool_name}: {str(e)}")
                    return None

            logger.debug(f"Tool info after instantiation: {tool_info}")
            return getattr(tool_info["instance"], method_name, None)
        except Exception as e:
            logger.error(f"Error getting tool method {method_name} for tool {tool_name}: {str(e)}")
            return None
        
    def get_tool_code(self, tool_name: str) -> str:
        logger.info(f"Getting tool code: {tool_name}")
        try:
            tool_enum = ToolsMapping[tool_name.lower()]
            tool_info = self.tools.get(tool_enum.name)
            if not tool_info:
                logger.warning(f"Tool {tool_name} not found.")
                return None
            tool_file = f"./tools/{tool_name}.py"  # Adjust the path as necessary
            try:
                with open(tool_file, 'r') as file:
                    tool_code = file.read()
            except FileNotFoundError:
                logger.error(f"Tool file not found: {tool_file}")
                return None
            return tool_code
        except Exception as e:
            logger.error(f"Error getting tool code for {tool_name}: {str(e)}")
            return None

class ActionTransformer:
    def __init__(self, tool_registry: ToolRegistry):
        self.tool_registry = tool_registry

    async def transform_action(self, action: Action) -> ComplexAction:
        logger.info(f"Transforming action: {action}")
        try:
            atomic_action = AtomicAction(
                tool=action.tool,
                action=action.action,
                # parameters={p.name: p.value for p in action.parameters} if action.parameters else None
                parameters=action.parameters,
                description=action.description
            )
            complex_action = ComplexAction(
                description=f"Executing {action.tool}.{action.action}",
                atomic_actions=[atomic_action]
            )

            # Generate micro actions using OpenAI
            await self.generate_micro_actions(complex_action)


            logger.debug(f"Transformed action: {complex_action}")
            return complex_action
        except Exception as e:
            logger.error(f"Error transforming action {action}: {str(e)}")
            raise

    async def generate_micro_actions(self, complex_action: ComplexAction) -> None:
        logger.debug(f"Generating micro actions for complex action: {complex_action}")
        for atomic_action in complex_action.atomic_actions:
            tool_name = atomic_action.tool
            
            # Get the tool file path
            tool_file = f"./tools/{tool_name}.py"  # Adjust the path as necessary
            try:
                with open(tool_file, 'r') as file:
                    tool_code = file.read()
                    # logger.debug(f"Tool code: {tool_code}")
            except FileNotFoundError:
                logger.error(f"Tool file not found: {tool_file}")
                return

            try:
                # Create the prompt for OpenAI
                # prompt = f"""Create multiple atomic actions and return an array of actions to be executed from the following complex action: {complex_action}.
                # using the below code from the tool '{tool_name}':
                # ```python
                # {tool_code}
                # ```
                # return an array of json object. no additional data is needed, no explanation, no comments, just the micro actions array.
                # """
                # supported_actions = self.tool_registry.tools[tool_name.lower()]["methods"]
                # prompt = f"""Create multiple atomic actions and return an array of actions to be executed from the following complex action: {complex_action}.
                # Use the code from the tool '{tool_name}' provided below:
                # ```python
                # {tool_code}
                # ```
                # Supported actions are only: {supported_actions}
                
                # Strictly Return only the JSON array of micro actions. Each object representing the micro actions. Each object should have the following structure:
                # {{
                #     "tool": "{tool_name}",
                #     "action": "action_name",
                #     "parameters": {{
                #         "param1": "value1",
                #         "param2": "value2"
                #     }}
                # }}

                # The 'tool' should always be in CamelCase.
                # The 'action' should be one of the methods available in the provided tool code.
                # The 'parameters' should include all necessary parameters for the action, with appropriate values.

                # Example of a desired response:
                # ```json
                # [
                #     {{
                #         "tool": "{tool_name}",
                #         "action": "navigate",
                #         "parameters": {{
                #             "url": "https://www.specific_url.com"
                #         }}
                #     }},
                #     {{
                #         "tool": "{tool_name}",
                #         "action": "perform_text_input",
                #         "parameters": {{
                #             "xpath": "//input[@id='search']",
                #             "text": "Search query"
                #         }}
                #     }},
                #     {{
                #         "tool": "{tool_name}",
                #         "action": "perform_click",
                #         "parameters": {{
                #             "xpath": "//button[@id='submit']"
                #         }}
                #     }}
                # ]

                # Example of an undesired response:
                # ```json
                # [
                #     {{
                #         "tool": "generic_placeholder",
                #         "action": "generic_placeholder",
                #         "parameters": {{
                #             "param1": "generic_placeholder",
                #             "param2": "generic_placeholder"
                #         }}
                #     }}
                # ]
                # ```

                # Ensure that:
                # 1. All actions are relevant to the complex action and the provided tool code.
                # 2. The array contains at least 2 and at most 5 atomic actions.
                # 3. Each action uses the correct method name from the tool code.
                # 4. All necessary parameters for each action are included.
                # 5. No explanations, comments, or additional text is included in the response.

                # Strictly return only the JSON array of micro actions.
                # """
                
                # # Call OpenAI API to get the micro actions
                # response = openai.chat.completions.create(
                #     model="gpt-4o-mini",
                #     messages=[
                #         {"role": "system", "content": "You are a helpful assistant."},
                #         {"role": "user", "content": prompt}
                #     ],
                #     max_tokens=1000,
                # )

                try:
                    supported_actions = self.tool_registry.tools[tool_name.lower()]["methods"]
                    
                    # Check if supported_actions is empty
                    if not supported_actions:
                        logger.error(f"No supported actions found for tool: {tool_name}")
                        return {"error": f"No supported actions found for tool: {tool_name}"}

                    prompt = f"""Create an array of atomic actions to execute the following complex action: {complex_action}.
                    Use ONLY the methods and parameters available in the '{tool_name}' tool code provided below:
                    ```python
                    {tool_code}
                    ```

                    Available methods for {tool_name}:
                    {', '.join(supported_actions)}

                    Return a JSON array of micro actions. Each object must have 4 keys: 
                    - tool: The name of the tool to use.
                    - action: The name of the method to call.
                    - description: A detailed description of the action, including the context, purpose, and specific details.
                    - parameters: The parameters to pass to the method, with descriptive values.

                    The following structure:
                    {{
                        "tool": "{tool_name}",
                        "action": "<method_name>",
                        "description": "<detailed description of the action, including context, purpose, and specific details>",
                        "parameters": {{
                            "<param_name>": "<descriptive_param_value>"
                        }}
                    }}

                    Rules:
                    1. The 'tool' must always be exactly "{tool_name}".
                    2. The 'action' must be one of the available methods listed above.
                    3. The 'parameters' must match the exact parameter names and types required by the method.
                    4. Include only necessary parameters for each action.
                    5. Generate 2 to 5 atomic actions.
                    6. Ensure all actions are relevant to the complex action and use only the provided tool code.
                    7. The description must be detailed and include:
                    - The specific context of the action
                    - The purpose or goal of the action
                    - Any relevant details from the complex action
                    - Specific information that might be reflected in the parameters
                    8. Parameters should have descriptive values that provide context even when viewed independently.
                    9. Do not include any explanations, comments, or additional text in the response.

                    Example of a valid response for {tool_name}:
                    
                    ```json
                    [
                        {{
                            "tool": "{tool_name}",
                            "action": "{supported_actions[0]}",
                            "description": "description of the action",
                            "parameters": {{
                                "param1": "value1",
                                "param2": "value2"
                            }}
                        }},
                        {{
                            "tool": "{tool_name}",
                            "action": "{supported_actions[0]}",
                            "description": "description of the action",
                            "parameters": {{
                                "param3": "value3",
                                "param4": "value4"
                            }}
                        }}
                    ]
                    ```
                    
                    Invalid responses will be rejected. Strictly return only the JSON array of micro actions that adhere to the above rules and use only the methods and parameters available in the provided tool code.
                    """              
                    try:
                        # Call OpenAI API to get the micro actions
                        # response = openai.chat.completions.create(
                        #     model="gpt-4o-mini",
                        #     messages=[
                        #         {"role": "system", "content": "You are a precise assistant that generates atomic actions based on complex actions and tool code."},
                        #         {"role": "user", "content": prompt}
                        #     ],
                        #     max_tokens=1000,
                        #     temperature=0.7  # Adjust this value to control randomness (0.0 for deterministic, 1.0 for more random)
                        # )
                        # logger.info(f"Calling OpenAI API with prompt: {prompt}")
                        response = await gemini_api_wrapper_json(f"You are a precise assistant that generates atomic actions based on complex actions and tool code. {prompt}")
                        logger.info(f"Gemini API response: {response}")
                    except Exception as e:
                        logger.error(f"Error generating micro actions: {str(e)}")
                        return {"error": f"Error generating micro actions - {str(e)}"}
                    
                    micro_actions_response = response
                    
                    logger.debug(f"Raw micro actions response: {micro_actions_response}")
                except Exception as e:
                    logger.error(f"Error generating micro actions: {str(e)}")
                    return {"error": f"Error generating micro actions - {str(e)}"}

                try:
                    review_prompt = f"""Review the following JSON array of micro actions and ensure it adheres to the rules and is valid.
                    Return the JSON array if it is valid, else if it is not valid, return a new JSON array with the suggested improvements.
                    ```json
                    {micro_actions_response}
                    ```

                    Available methods for {tool_name}:
                    {', '.join(supported_actions)}

                    Return a JSON array of micro actions. Each object must have 4 keys: 
                    - tool: The name of the tool to use.
                    - action: The name of the method to call.
                    - description: A detailed description of the action, including the context, purpose, and specific details.
                    - parameters: The parameters to pass to the method, with descriptive values.

                    The following structure:
                    {{
                        "tool": "{tool_name}",
                        "action": "<method_name>",
                        "description": "<detailed description of the action, including context, purpose, and specific details>",
                        "parameters": {{
                            "<param_name>": "<descriptive_param_value>"
                        }}
                    }}

                    Rules:
                    1. The 'tool' must always be exactly "{tool_name}".
                    2. The 'action' must be one of the available methods listed above.
                    3. The 'parameters' must match the exact parameter names and types required by the method.
                    4. Include only necessary parameters for each action.
                    5. Generate 2 to 5 atomic actions.
                    6. Ensure all actions are relevant to the complex action and use only the provided tool code.
                    7. The description must be detailed and include:
                    - The specific context of the action
                    - The purpose or goal of the action
                    - Any relevant details from the complex action
                    - Specific information that might be reflected in the parameters
                    8. Parameters should have descriptive values that provide context even when viewed independently.
                    9. Do not include any explanations, comments, or additional text in the response.

                    Example of a valid response for {tool_name}:
                    
                    ```json
                    [
                        {{
                            "tool": "{tool_name}",
                            "action": "{supported_actions[0]}",
                            "description": "description of the action",
                            "parameters": {{
                            "param1": "value1",
                            "param2": "value2"
                            }}
                        }},
                        {{
                            "tool": "{tool_name}",
                            "action": "{supported_actions[0]}",
                            "description": "description of the action",
                            "parameters": {{
                            "param3": "value3",
                            "param4": "value4"
                            }}
                        }}
                    ]
                    ```
                    
                    Invalid responses will be rejected. Strictly return only the JSON array of micro actions that adhere to the above rules and use only the methods and parameters available in the provided tool code.
                    """  

                    # review_response = openai.chat.completions.create(
                    #     model="gpt-4o-mini",
                    #     messages=[
                    #         {"role": "system", "content": "You are a precise assistant that reviews JSON arrays of micro actions and ensures they adhere to the rules and are valid."},
                    #         {"role": "user", "content": review_prompt}
                    #     ],
                    #     max_tokens=1000,
                    #     temperature=0.7
                    # )
                    # logger.info(f"Calling OpenAI API with prompt: {review_prompt}")
                    review_response = await gemini_api_wrapper_json(f"You are a precise assistant that reviews JSON arrays of micro actions and ensures they adhere to the rules and are valid. {review_prompt}")
                    logger.info(f"Gemini API response: {review_response}")
                except Exception as e:
                    logger.error(f"Error reviewing micro actions: {str(e)}")
                    return {"error": f"Error reviewing micro actions - {str(e)}"}


                try:
                    # Process the response to extract the actions
                    micro_actions_review_response = review_response
                    if not micro_actions_review_response:
                        logger.error("Received an empty response from OpenAI API.")
                        return {"error": "Received an empty response from OpenAI API."}
                    logger.debug(f"Raw micro actions response: {micro_actions_review_response}")
                    # # extract the micro_actions array from the response ```python{code}```
                    # code_blocks = re.findall(r'python(.*?)', micro_actions_response, re.DOTALL)
                    # logger.debug(f"Micro actions: {code_blocks}")

                    # parse the micro_actions array from the response
                    # Extract JSON from the response
                    # json_match = re.search(r'```json(.*?)```', micro_actions_review_response, re.DOTALL)
                    # if json_match:
                    #     micro_actions_json = json_match.group(1).strip()
                    # elif micro_actions_review_response.startswith('['):
                    #     micro_actions_json = micro_actions_review_response
                    # else:
                    #     logger.error("No valid JSON found in the response.")
                    #     return {"error": "No valid JSON found in the response."}
                    micro_actions_json = micro_actions_review_response
                    logger.debug(f"Micro actions JSON: {micro_actions_json}")
                except Exception as e:
                    logger.error(f"Error extracting micro actions JSON: {str(e)}")
                    return {"error": f"Error extracting micro actions JSON - {str(e)}"}

                # # Now parse the JSON
                # try:
                #     micro_actions = json.loads(micro_actions_json)
                # except json.JSONDecodeError as e:
                #     logger.error(f"Error parsing JSON: {str(e)}")
                #     return {"error": f"Error parsing JSON: {str(e)}"}

                # Here you would need to parse the micro_actions and add them to the complex action
                # For now, we will just log them
                # Assuming micro_actions is a list of dictionaries representing atomic actions
                complex_action.atomic_actions.clear()
                for action in micro_actions_json:
                    # Convert the string representation of actions back to AtomicAction objects
                    try:
                        action_obj = AtomicAction(**action)
                        
                        # Check for duplicates before appending
                        if action_obj not in complex_action.atomic_actions:
                            logger.debug(f"Appending micro action: {action_obj}")
                            complex_action.atomic_actions.append(action_obj)
                        else:
                            logger.debug(f"Duplicate action found, not appending: {action_obj}")
                    except Exception as e:
                        logger.error(f"Error creating AtomicAction from {action}: {str(e)}")
            except Exception as e:
                logger.error(f"Error generating micro actions: {str(e)}")
                raise
    
    async def review_and_update_micro_action(self, complex_action: ComplexAction, tool_name: str, tool_code: str, micro_action: Dict[str, Any], screenshot: str) -> Dict[str, Any]:
        logger.info(f"Reviewing and updating micro action: {micro_action}")
        prompt = f"""Review the following micro_action and the current state of the web browser (provided as a screenshot).
        Create an updated micro_action based on this information and the tool code.

        complex_action description: {complex_action.description}

        Tool name: {tool_name}
        Tool code:
        ```python
        {tool_code}
        ```

        Current micro_action:
        {micro_action}

        Analyze the screenshot and provide an updated micro_action that takes into account the current state of the browser.
        """

        response = self.openai_client.chat.completions.create(
            model="gpt-4-vision-preview",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{screenshot}"}
                        }
                    ],
                }
            ],
            max_tokens=300,
        )

        updated_micro_action = response.choices[0].message.content
        return json.loads(updated_micro_action)

class CodeExecutor:
    def __init__(self, tool_registry: ToolRegistry):
        self.tool_registry = tool_registry

    def _validate_tool_params(self, tool_name: str, params: dict) -> dict:
        """Validate and sanitize tool parameters before execution."""
        if not params:
            return params

        validated = dict(params)  # Copy

        # Block dangerous parameter patterns
        dangerous_keys = ["__import__", "eval", "exec", "os.system", "subprocess"]
        for key, value in params.items():
            if isinstance(value, str):
                for dangerous in dangerous_keys:
                    if dangerous in value.lower():
                        raise ValueError(f"Potentially dangerous parameter value detected in '{key}'")

        # Validate file paths if present
        path_keys = ["path", "file_path", "source", "destination", "src", "dst", "directory"]
        for key in path_keys:
            if key in validated and isinstance(validated[key], str):
                resolved = os.path.realpath(os.path.expanduser(validated[key]))
                workspace = os.path.realpath(os.environ.get("WORKSPACE_DIR", os.path.expanduser("~/workspace")))
                if not resolved.startswith(workspace):
                    raise ValueError(f"Path '{validated[key]}' resolves outside workspace")

        return validated

    async def execute_atomic_action(self, action: AtomicAction) -> Any:
        logger.info(f"Executing atomic action: {action}")
        try:
            # Validate parameters before execution
            if action.parameters:
                action.parameters = self._validate_tool_params(action.tool, action.parameters)

            logger.debug(f"Getting tool method: {action.tool}, {action.action}")
            tool_method = self.tool_registry.get_tool_method(action.tool, action.action)
            if not tool_method:
                raise ValueError(f"Method {action.action} not found for tool {action.tool}")

            logger.debug(f"Executing {action.tool}.{action.action} with params: {action.parameters}")
            result = await tool_method(**action.dict()) if action else await tool_method()
            # add functionality to review the result and ask for clarification if needed
            # add functionality to ask for clarification if the result is not what was expected
            # add functionality to ask for clarification if the result contains partial data
            # add functionality to ask for clarification if the result contains no data
            # add functionality to ask for clarification if the result contains unexpected data
            # add functionality to ask for clarification if the result contains an error
            # add functionality to ask for clarification if the result contains an exception


            return result
        except Exception as e:
            logger.error(f"Error executing atomic action: {str(e)}")
            return {"error": str(e)}

    async def execute_complex_action(self, complex_action: ComplexAction) -> List[Any]:
        results = []
        previous_screenshot = None
        previous_tool_code = None
        try:
            logger.debug(f"Executing complex action: {complex_action}")

            for atomic_action in complex_action.atomic_actions:
                if previous_screenshot and previous_tool_code:
                    updated_micro_action = await self.action_transformer.review_and_update_micro_action(complex_action, atomic_action.tool, self.tool_registry.get_tool_code(atomic_action.tool), atomic_action.dict(), previous_screenshot)
                    result = await self.execute_atomic_action(updated_micro_action)
                    previous_screenshot = result.get("screenshot")
                    previous_tool_code = self.tool_registry.get_tool_code(atomic_action.tool)
                else:
                    result = await self.execute_atomic_action(atomic_action)
                # Get the tool file path
                # tool_file = f"./tools/{atomic_action.tool}.py"  # Adjust the path as necessary
                # try:
                #     with open(tool_file, 'r') as file:
                #         tool_code = file.read()
                # except FileNotFoundError:
                #     logger.error(f"Tool file not found: {tool_file}")
                #     return
                # if 'screenshot' in result:
                #     updated_micro_action = await self.action_transformer.review_and_update_micro_action(atomic_action.tool, tool_code, atomic_action.dict(), result["screenshot"])
                #     atomic_action.parameters = updated_micro_action

                #log true/false if the result has a screenshot
                logger.debug(f"Result has screenshot: {result}")
                results.append(result)
            # complex_action.atomic_actions.clear()
        except Exception as e:
            logger.error(f"Error executing complex action: {str(e)}")
        return results

class ToolManager:
    def __init__(self):
        try:
            self.tool_registry = ToolRegistry()
            self.action_transformer = ActionTransformer(self.tool_registry)
            self.code_executor = CodeExecutor(self.tool_registry)

            # Register all tools here
            self.register_tools()
        except Exception as e:
            logger.error(f"Error initializing ToolManager: {str(e)}")

    def register_tools(self):
        try:
            # self.register_tool("web_browser", "tools.web_browser", ["execute", "perform_click", "perform_text_input", "perform_dropdown_selection", "perform_navigation", "perform_interactive_component", "perform_form_action", "perform_media_action", "perform_accessibility_action"])
            self.register_tool("web_browser", "tools.web_browser", ["execute"])
            self.register_tool("file", "tools.file", ["execute", "read_file", "write_file", "copy_file", "move_file", "delete_file", "list_directory"])
            self.register_tool("email", "tools.email", ["execute", "send_email"])
            self.register_tool("voice", "tools.voice", ["execute"])
            self.register_tool("chatgpt", "tools.chatgpt", ["execute"])
            self.register_tool("desktop", "tools.desktop", ["execute", "perform_click", "perform_text_input", "perform_dropdown_selection", "perform_navigation", "perform_interactive_component", "perform_form_action", "perform_media_action", "perform_accessibility_action"])
            self.register_tool("database", "tools.database", ["execute", "query", "insert", "update", "delete"])
            self.register_tool("social_media", "tools.social_media", ["execute", "post_update", "get_feed"])
            self.register_tool("data_analysis", "tools.data_analysis", ["execute", "load_data", "describe_data", "plot_data", "filter_data"])
            # self.register_tool("web", "tools.web", ["execute"])
        except Exception as e:
            logger.error(f"Error registering tools: {str(e)}")

    def register_tool(self, name: str, module_path: str, methods: List[str]):
        try:
            self.tool_registry.register_tool(name, module_path, methods)
            logger.info(f"Tool registered: {name}")
        except Exception as e:
            logger.error(f"Error registering tool {name}: {str(e)}")

    async def execute_action(self, action_data: Dict[str, Any]) -> Any:
        logger.info(f"Executing action: {action_data}")
        try:
            action = Action(**action_data)
            logger.info(f"Transformed action: {action}")
            complex_action = await self.action_transformer.transform_action(action)
            logger.info(f"Transformed action: {complex_action}")
            results = await self.code_executor.execute_complex_action(complex_action)
            return results
        except ValidationError as e:
            logger.error(f"Invalid action data: {e}")
            return {"error": f"Invalid action data - {e}"}
        except Exception as e:
            logger.error(f"Error executing action: {str(e)}")
            return {"error": f"Error executing action - {str(e)}"}

# Usage
async def main():
    try:
        tool_manager = ToolManager()

        action_data = {
            "tool": "WebBrowser",
            "action": "navigate",
            "parameters": [
                {"name": "url", "type": "str", "value": "https://www.example.com"}
            ]
        }
        result = await tool_manager.execute_action(action_data)
        print(result)
    except Exception as e:
        logger.error(f"Error in main: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())