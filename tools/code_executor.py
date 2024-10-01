# import re
# import asyncio
# import textwrap
# from functools import wraps
# import time
# from typing import List, Dict, Any
# from utils.logger import logger
# import openai
# import os
# from tools.base import Base

# class CodeExecutor:
#     def __init__(self):
#         self.common_imports = [
#             "import asyncio",
#             "from typing import List, Dict, Any",
#             "from tools.base import Base",
#             "from tools.chatgpt import ChatGPT",
#             "from tools.web_browser import WebBrowser",
#             "from tools.file import File",
#             "from tools.database import Database",
#             "from tools.data_analysis import DataAnalysis",
#             "from tools.voice import Voice",
#             "from tools.web import Web",
#             "from tools.email import Email",
#             "from tools.social_media import SocialMedia",
#             # Add more common imports as needed
#         ]
#         self.common_type_definitions = [
#             "Base = Any  # Type definition for Base",
#             "ChatGPT = Any  # Type definition for ChatGPT",
#             "WebBrowser = Any  # Type definition for WebBrowser",
#             "File = Any  # Type definition for File",
#             "Database = Any  # Type definition for Database",
#             "DataAnalysis = Any  # Type definition for DataAnalysis",
#             "Email = Any  # Type definition for Email",
#             "SocialMedia = Any  # Type definition for SocialMedia",
#             "Voice = Any  # Type definition for Voice",
#             "Web = Any  # Type definition for Web",
#             # Add more type definitions as needed
#         ]
#         openai.api_key = os.getenv("OPENAI_API_KEY")

#     def extract_code_from_markdown(self, markdown: str) -> str:
#         try:
#             match = re.search(r'```python\n(.*?)\n```', markdown, re.DOTALL)
#             if match:
#                 return match.group(1)
#             return None
#         except Exception as e:
#             logger.error(f"Error parsing markdown: {str(e)}")
#             return None

#     def add_imports_and_types(self, code: str) -> str:
#         imports = "\n".join(self.common_imports)
#         types = "\n".join(self.common_type_definitions)
#         return f"{imports}\n\n{types}\n\n{code}"

#     async def debug_and_fix_code(self, code: str, error: str) -> str:
#         prompt = f"""
#         The following Python code encountered an error:

#         ```python
#         {code}
#         ```

#         Error message:
#         {error}

#         Please analyze the code, identify the issue, and provide a corrected version of the code.
#         Only return the corrected code block, no explanations.
#         """

#         try:
#             response = openai.chat.completions.create(
#                 model="gpt-4o-mini",
#                 messages=[{"role": "user", "content": prompt}],
#                 max_tokens=1000
#             )
#             return response.choices[0].message.content.strip()
#         except Exception as e:
#             logger.error(f"Error calling OpenAI API: {str(e)}")
#             return None

#     async def suggest_missing_imports(self, code: str, error: str) -> str:
#         prompt = f"""
#         The following error occurred in Python code:

#         ```python
#         {code}
#         ```

#         Error message:
#         {error}

#         Please suggest any necessary imports that might be missing to resolve this error.
#         Only return the import statements, no explanations.
#         """

#         try:
#             response = openai.chat.completions.create(
#                 model="gpt-4o-mini",
#                 messages=[{"role": "user", "content": prompt}],
#                 max_tokens=100
#             )
#             return response.choices[0].message.content.strip()
#         except Exception as e:
#             logger.error(f"Error calling OpenAI API for missing imports: {str(e)}")
#             return ""

#     async def execute_async_code(self, code: str, max_attempts: int = 3) -> str:
#         logger.info(f"Executing code: {code}")
#         code_block = self.extract_code_from_markdown(code)
#         if not code_block:
#             return "No code block found in the input"

#         code_with_imports = self.add_imports_and_types(code_block)

#         for attempt in range(max_attempts):
#             try:
#                 local_vars = {}
#                 exec(f"async def __async_exec():\n{textwrap.indent(code_with_imports, '    ')}", globals(), local_vars)
#                 async_exec = local_vars['__async_exec']
#                 return await async_exec()
#             except Exception as e:
#                 logger.error(f"Error executing async code (Attempt {attempt + 1}/{max_attempts}): {str(e)}")
#                 if attempt < max_attempts - 1:
#                     logger.info("Attempting to debug and fix the code...")
#                     fixed_code = await self.debug_and_fix_code(code_with_imports, str(e))
#                     if fixed_code:
#                         code_with_imports = fixed_code
#                     else:
#                         logger.error("Failed to fix the code. Retrying with original code.")

#                     # Check for missing imports
#                     if "not defined" in str(e):
#                         missing_imports = await self.suggest_missing_imports(code_with_imports, str(e))
#                         if missing_imports:
#                             code_with_imports = f"{missing_imports}\n\n{code_with_imports}"
#                 else:
#                     raise

#     async def execute_with_retry(self, markdown_code: str) -> str:
#         logger.info(f"Executing code: {markdown_code}")
#         try:
#             result = await self.execute_async_code(markdown_code)
#             return result
#         except Exception as e:
#             return f"Error executing code after multiple attempts: {str(e)}"

import asyncio
from typing import Dict, Any, List, Optional, Callable
from pydantic import BaseModel, ValidationError
from importlib import import_module
from utils.logger import logger
# from tools.tool_manager import ToolManager, ToolRegistry

# class ActionParameter(BaseModel):
#     name: str
#     type: str
#     value: Any

class AtomicAction(BaseModel):
    tool: str
    action: str
    parameters: Optional[Dict[str, Any]] = None

class ComplexAction(BaseModel):
    description: str
    atomic_actions: List[AtomicAction]

# class Action(BaseModel):
#     tool: str
#     action: str
#     parameters: Optional[List[ActionParameter]] = None

# class ToolRegistry:
#     def __init__(self):
#         self.tools: Dict[str, Dict[str, Callable]] = {}

#     def register_tool(self, name: str, module_path: str, methods: List[str]):
#         try:
#             module = import_module(module_path)
#             tool_class = getattr(module, name)
#             tool_instance = tool_class()
#             self.tools[name] = {
#                 method: getattr(tool_instance, method)
#                 for method in methods
#                 if hasattr(tool_instance, method)
#             }
#             logger.info(f"Successfully registered tool: {name}")
#         except Exception as e:
#             logger.error(f"Failed to register tool {name}: {str(e)}")

#     def get_tool_method(self, tool_name: str, method_name: str) -> Optional[Callable]:
#         tool = self.tools.get(tool_name)
#         if tool:
#             return tool.get(method_name)
#         return None

# class ActionTransformer:
#     def __init__(self, tool_registry: ToolRegistry):
#         self.tool_registry = tool_registry

#     async def transform_action(self, action: Action) -> ComplexAction:
#         # This method would contain logic to transform a high-level action
#         # into a series of atomic actions. For now, we'll use a simple 1:1 mapping.
#         atomic_action = AtomicAction(
#             tool=action.tool,
#             action=action.action,
#             parameters={p.name: p.value for p in action.parameters} if action.parameters else None
#         )
#         return ComplexAction(
#             description=f"Executing {action.tool}.{action.action}",
#             atomic_actions=[atomic_action]
#         )

class CodeExecutor:
    def __init__(self, tool_registry: Any):
        self.tool_registry = tool_registry

    async def execute_atomic_action(self, action: AtomicAction) -> Any:
        try:
            tool_method = self.tool_registry.get_tool_method(action.tool, action.action)
            if not tool_method:
                raise ValueError(f"Method {action.action} not found for tool {action.tool}")

            logger.debug(f"Executing {action.tool}.{action.action} with params: {action.parameters}")
            result = await tool_method(**action.parameters) if action.parameters else await tool_method()
            return result
        except Exception as e:
            logger.error(f"Error executing atomic action: {str(e)}")
            return {"error": str(e)}

    async def execute_complex_action(self, complex_action: ComplexAction) -> List[Any]:
        results = []
        for atomic_action in complex_action.atomic_actions:
            result = await self.execute_atomic_action(atomic_action)
            results.append(result)
        return results

# class ToolManager:
#     def __init__(self):
#         self.tool_registry = ToolRegistry()
#         self.action_transformer = ActionTransformer(self.tool_registry)
#         self.code_executor = CodeExecutor(self.tool_registry)

#         # Register all tools here
#         self.register_tools()

#     def register_tools(self):
#         self.register_tool("WebBrowser", "tools.web_browser", ["execute", "perform_click", "perform_text_input", "perform_dropdown_selection", "perform_navigation", "perform_interactive_component", "perform_form_action", "perform_media_action", "perform_accessibility_action"])
#         self.register_tool("File", "tools.file", ["execute", "read_file", "write_file", "copy_file", "move_file", "delete_file", "list_directory"])
#         self.register_tool("Email", "tools.email", ["execute", "send_email"])
#         self.register_tool("Voice", "tools.voice", ["execute"])
#         self.register_tool("ChatGPT", "tools.chatgpt", ["execute"])
#         self.register_tool("Desktop", "tools.desktop", ["execute", "perform_click", "perform_text_input", "perform_dropdown_selection", "perform_navigation", "perform_interactive_component", "perform_form_action", "perform_media_action", "perform_accessibility_action"])
#         self.register_tool("Database", "tools.database", ["execute", "query", "insert", "update", "delete"])
#         self.register_tool("SocialMedia", "tools.social_media", ["execute", "post_update", "get_feed"])
#         self.register_tool("DataAnalysis", "tools.data_analysis", ["execute", "load_data", "describe_data", "plot_data", "filter_data"])
#         self.register_tool("Web", "tools.web", ["execute"])

#     def register_tool(self, name: str, module_path: str, methods: List[str]):
#         self.tool_registry.register_tool(name, module_path, methods)

#     async def execute_action(self, action_data: Dict[str, Any]) -> Any:
#         try:
#             action = Action(**action_data)
#             complex_action = await self.action_transformer.transform_action(action)
#             results = await self.code_executor.execute_complex_action(complex_action)
#             return results
#         except ValidationError as e:
#             logger.error(f"Invalid action data: {e}")
#             return {"error": f"Invalid action data - {e}"}

# Usage
async def main():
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

if __name__ == "__main__":
    asyncio.run(main())
