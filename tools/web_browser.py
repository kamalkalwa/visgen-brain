# import pyautogui
# from typing import Dict, Any
# from tools.base import Base
# from utils.logger import logger
# from selenium import webdriver
# from selenium.webdriver.common.by import By
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.common.action_chains import ActionChains
# from PIL import Image
# from io import BytesIO
# import base64

# class WebBrowser(Base):
#     name = "web_browser"
#     description = "Control the web browser, including navigation, form submission, and media control"

#     def __init__(self):
#         super().__init__()
#         self.driver = webdriver.Chrome()  # You may need to adjust this based on your preferred browser
#         self.actions = ActionChains(self.driver)

#     async def capture_screenshot(self):
#         logger.info("Capturing screenshot")
#         screenshot = self.driver.get_screenshot_as_png()
#         img = Image.open(BytesIO(screenshot))
#         buffered = BytesIO()
#         img.save(buffered, format="PNG")
#         return base64.b64encode(buffered.getvalue()).decode()

#     async def execute(self, action: Dict[str, Any], **kwargs) -> Dict[str, Any]:
#         """
#         Perform a web browser action.

#         Args:
#             action (Dict[str, Any]): The action to perform.
#             **kwargs: Action-specific parameters.

#         Returns:
#             Dict[str, Any]: The result of the action.
#         """
#         logger.info(f"Performing action: {action} with kwargs: {kwargs}")
#         try:
#             action_map = {
#                 "click": self.perform_click,
#                 "type": self.perform_text_input,
#                 "select": self.perform_dropdown_selection,
#                 "navigate": self.perform_navigation,
#                 "interact": self.perform_interactive_component,
#                 "form": self.perform_form_action,
#                 "media": self.perform_media_action,
#                 "accessibility": self.perform_accessibility_action,
#                 "search": self.perform_search,
#                 "scrape": self.perform_web_scraping
#             }

#             if action in action_map:
#                 logger.info(f"Performing action: {action}")
#                 result = await action_map[action](**kwargs)
#                 result["screenshot"] = await self.capture_screenshot()
#                 return result
#             else:
#                 logger.error(f"Unknown web browser action: {action}")
#                 raise ValueError(f"Unknown web browser action: {action}")
#         except Exception as e:
#             return {"status": "error", "message": str(e)}

#     async def perform_click(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing click with kwargs: {kwargs}")
#         try:
#             click_type = kwargs.get('click_type', 'single')
#             element = self.driver.find_element(By.XPATH, kwargs.get('xpath'))
            
#             if click_type == 'single':
#                 element.click()
#             elif click_type == 'double':
#                 self.actions.double_click(element).perform()
#             elif click_type == 'right':
#                 self.actions.context_click(element).perform()
#             elif click_type == 'drag':
#                 target = self.driver.find_element(By.XPATH, kwargs.get('target_xpath'))
#                 self.actions.drag_and_drop(element, target).perform()

#             return {"status": "success", "action": "click", "type": click_type}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}

#     async def perform_text_input(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing text input with kwargs: {kwargs}")
#         try:
#             element = self.driver.find_element(By.XPATH, kwargs.get('xpath'))
#             text = kwargs.get('text', '')
            
#             if kwargs.get('paste', False):
#                 pyautogui.hotkey('ctrl', 'v')  # Paste text
#             else:
#                 element.send_keys(text)

#             if kwargs.get('format'):
#                 # Implement text formatting (bold, italic, etc.) based on the specific application
#                 pass

#             return {"status": "success", "action": "type", "text": text}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}

#     async def perform_dropdown_selection(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing dropdown selection with kwargs: {kwargs}")
#         try:
#             element = self.driver.find_element(By.XPATH, kwargs.get('xpath'))
            
#             if kwargs.get('open', False):
#                 element.click()
            
#             if kwargs.get('select'):
#                 option = element.find_element(By.XPATH, f"//option[text()='{kwargs['select']}']")
#                 option.click()

#             if kwargs.get('multi_select'):
#                 for item in kwargs['multi_select']:
#                     option = element.find_element(By.XPATH, f"//option[text()='{item}']")
#                     self.actions.key_down(Keys.CONTROL).click(option).key_up(Keys.CONTROL).perform()

#             return {"status": "success", "action": "select"}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}

#     async def perform_navigation(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing navigation with kwargs: {kwargs}")
#         try:
#             if kwargs.get('url'):
#                 self.driver.get(kwargs['url'])
#             elif kwargs.get('scroll'):
#                 self.driver.execute_script(f"window.scrollBy(0, {kwargs['scroll']});")
#             elif kwargs.get('back'):
#                 self.driver.back()
#             elif kwargs.get('forward'):
#                 self.driver.forward()

#             return {"status": "success", "action": "navigate"}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}

#     async def perform_interactive_component(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing interactive component with kwargs: {kwargs}")
#         try:
#             element = self.driver.find_element(By.XPATH, kwargs.get('xpath'))
            
#             if kwargs.get('slider'):
#                 self.actions.click_and_hold(element).move_by_offset(kwargs['slider'], 0).release().perform()
#             elif kwargs.get('resize'):
#                 self.actions.click_and_hold(element).move_by_offset(kwargs['resize'][0], kwargs['resize'][1]).release().perform()
#             elif kwargs.get('hover'):
#                 self.actions.move_to_element(element).perform()

#             return {"status": "success", "action": "interact"}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}

#     async def perform_form_action(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing form action with kwargs: {kwargs}")
#         try:
#             form = self.driver.find_element(By.XPATH, kwargs.get('form_xpath'))
            
#             if kwargs.get('submit'):
#                 form.submit()
#             elif kwargs.get('reset'):
#                 form.reset()
#             elif kwargs.get('upload'):
#                 file_input = form.find_element(By.XPATH, ".//input[@type='file']")
#                 file_input.send_keys(kwargs['upload'])

#             return {"status": "success", "action": "form"}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}

#     async def perform_media_action(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing media action with kwargs: {kwargs}")
#         try:
#             element = self.driver.find_element(By.XPATH, kwargs.get('xpath'))
            
#             if kwargs.get('play'):
#                 element.click()  # Assuming click toggles play/pause
#             elif kwargs.get('seek'):
#                 # This is a simplified example; actual implementation may vary based on the media player
#                 self.driver.execute_script(f"arguments[0].currentTime = {kwargs['seek']};", element)

#             return {"status": "success", "action": "media"}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}

#     async def perform_accessibility_action(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing accessibility action with kwargs: {kwargs}")
#         try:
#             if kwargs.get('keyboard_nav'):
#                 self.actions.send_keys(Keys.TAB).perform()
#             elif kwargs.get('zoom'):
#                 self.driver.execute_script(f"document.body.style.zoom = '{kwargs['zoom']}%'")

#             return {"status": "success", "action": "accessibility"}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}
        
#     async def perform_search(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing search with kwargs: {kwargs}")
#         try:
#             element = self.driver.find_element(By.XPATH, kwargs.get('xpath'))
#             text = element.text
#             return {"status": "success", "action": "search", "text": text}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}
        
#     async def perform_web_scraping(self, **kwargs) -> Dict[str, Any]:
#         logger.info(f"Performing web scraping with kwargs: {kwargs}")
#         try:
#             element = self.driver.find_element(By.XPATH, kwargs.get('xpath'))
#             text = element.text
#             return {"status": "success", "action": "scrape", "text": text}
#         except Exception as e:
#             return {"status": "error", "message": str(e)}
        
   


# Uncomment if you need nest_asyncio
# import nest_asyncio
# nest_asyncio.apply()

# class BBox(TypedDict):
#     x: float
#     y: float
#     text: str
#     type: str
#     ariaLabel: str

# class Prediction(TypedDict):
#     action: str
#     args: Optional[List[str]]

# class AgentState(TypedDict):
#     page: Page
#     input: str
#     img: str
#     bboxes: List[BBox]
#     prediction: Prediction
#     scratchpad: List[BaseMessage]
#     observation: str

# class WebBrowser:
#     def __init__(self):
#         self._getpass("OPENAI_API_KEY")
#         self.load_mark_page_script()
#         # self.setup_helper_functions()
#         self.setup_llm_and_agent()
#         self.setup_tools()
#         self.setup_graph()

#     @staticmethod
#     def _getpass(env_var: str):
#         if not os.environ.get(env_var):
#             os.environ[env_var] = getpass(f"{env_var}=")

#     def load_mark_page_script(self):
#         logger.info("Loading mark_page.js")
#         try:
#             with open(f"./tools/mark_page.js") as f:
#                 self.mark_page_script = f.read()
#         except Exception as e:
#             logger.error(f"Failed to load mark_page.js: {str(e)}")
#             raise RuntimeError(f"Failed to load mark_page.js: {str(e)}")


#     def setup_llm_and_agent(self):
#         logger.info("Setting up LLM and agent")
#         try:
#             prompt = hub.pull("wfh/web-voyager")
#             self.llm = ChatOpenAI(model="gpt-4-vision-preview", max_tokens=4096)
#             self.agent = self.annotate | RunnablePassthrough.assign(
#                 prediction=self.format_descriptions | prompt | self.llm | StrOutputParser() | self.parse
#             )
#         except Exception as e:
#             logger.error(f"Failed to set up LLM and agent: {str(e)}")
#             raise RuntimeError(f"Failed to set up LLM and agent: {str(e)}")

#     def setup_tools(self):
#         logger.info("Setting up tools")
#         try:
#             self.tools = {
#                 "Click": self.click,
#                 "Type": self.type_text,
#                 "Scroll": self.scroll,
#                 "Wait": self.wait,
#                 "GoBack": self.go_back,
#             }
#         except Exception as e:
#             logger.error(f"Failed to set up tools: {str(e)}")
#             raise RuntimeError(f"Failed to set up tools: {str(e)}")
    


#     def setup_graph(self):
#         logger.info("Setting up graph")
#         try:
#             graph_builder = StateGraph(AgentState)
#             graph_builder.add_node("agent", self.agent)
#             graph_builder.add_edge(START, "agent")
#             graph_builder.add_node("update_scratchpad", self.update_scratchpad)
#             graph_builder.add_edge("update_scratchpad", "agent")

#             for node_name, tool in self.tools.items():
#                 # graph_builder.add_node(
#                 #     node_name,
#                 #     RunnableLambda(tool) | (lambda observation: {"observation": observation}),
#                 # )
#                 # graph_builder.add_edge(node_name, "update_scratchpad")
#                 runnable = RunnableLambda(tool)
#                 # Ensure the output is processed correctly
#                 processed_runnable = runnable | (lambda observation: {"observation": observation})
#                 graph_builder.add_node(node_name, processed_runnable)
#                 graph_builder.add_edge(node_name, "update_scratchpad")

#             graph_builder.add_conditional_edges("agent", self.select_tool)
#             self.graph = graph_builder.compile()
#         except Exception as e:
#             logger.error(f"Failed to set up graph: {str(e)}")
#             raise RuntimeError(f"Failed to set up graph: {str(e)}")

#     @staticmethod
#     async def click(state: AgentState):
#         logger.info(f"Performing click action: {state}")
#         try:
#             page = state["page"]
#             click_args = state["prediction"]["args"]
#             if click_args is None or len(click_args) != 1:
#                 return f"Failed to click bounding box labeled as number {click_args}"
#             bbox_id = int(click_args[0])
#             bbox = state["bboxes"][bbox_id]
#             x, y = bbox["x"], bbox["y"]
#             await page.mouse.click(x, y)
#             return f"Clicked {bbox_id}"
#         except Exception as e:
#             logger.error(f"Error in click action: {str(e)}")
#             raise RuntimeError(f"Error in click action: {str(e)}")

#     @staticmethod
#     async def type_text(state: AgentState):
#         logger.info(f"Performing type_text action: {state}")
#         try:
#             page = state["page"]
#             type_args = state["prediction"]["args"]
#             if type_args is None or len(type_args) != 2:
#                 return f"Failed to type in element from bounding box labeled as number {type_args}"
#             bbox_id = int(type_args[0])
#             bbox = state["bboxes"][bbox_id]
#             x, y = bbox["x"], bbox["y"]
#             text_content = type_args[1]
#             await page.mouse.click(x, y)
#             select_all = "Meta+A" if platform.system() == "Darwin" else "Control+A"
#             await page.keyboard.press(select_all)
#             await page.keyboard.press("Backspace")
#             await page.keyboard.type(text_content)
#             await page.keyboard.press("Enter")
#             return f"Typed {text_content} and submitted"
#         except Exception as e:
#             logger.error(f"Error in type_text action: {str(e)}")
#             raise RuntimeError(f"Error in type_text action: {str(e)}")

#     @staticmethod
#     async def scroll(state: AgentState):
#         logger.info(f"Performing scroll action: {state}")
#         try:
#             page = state["page"]
#             scroll_args = state["prediction"]["args"]
#             if scroll_args is None or len(scroll_args) != 2:
#                 return "Failed to scroll due to incorrect arguments."

#             target, direction = scroll_args

#             if target.upper() == "WINDOW":
#                 scroll_amount = 500
#                 scroll_direction = -scroll_amount if direction.lower() == "up" else scroll_amount
#                 await page.evaluate(f"window.scrollBy(0, {scroll_direction})")
#             else:
#                 scroll_amount = 200
#                 target_id = int(target)
#                 bbox = state["bboxes"][target_id]
#                 x, y = bbox["x"], bbox["y"]
#                 scroll_direction = -scroll_amount if direction.lower() == "up" else scroll_amount
#                 await page.mouse.move(x, y)
#                 await page.mouse.wheel(0, scroll_direction)

#             return f"Scrolled {direction} in {'window' if target.upper() == 'WINDOW' else 'element'}"
#         except Exception as e:
#             logger.error(f"Error in scroll action: {str(e)}")
#             raise RuntimeError(f"Error in scroll action: {str(e)}")

#     @staticmethod
#     async def wait(state: AgentState):
#         logger.info(f"Performing wait action: {state}")
#         try:
#             sleep_time = 5
#             await asyncio.sleep(sleep_time)
#             return f"Waited for {sleep_time}s."
#         except Exception as e:
#             logger.error(f"Error in wait action: {str(e)}")
#             raise RuntimeError(f"Error in wait action: {str(e)}")

#     @staticmethod
#     async def go_back(state: AgentState):
#         logger.info(f"Performing go_back action: {state}")
#         try:
#             page = state["page"]
#             await page.go_back()
#             return f"Navigated back a page to {page.url}."
#         except Exception as e:
#             logger.error(f"Error in go_back action: {str(e)}")
#             raise RuntimeError(f"Error in go_back action: {str(e)}")

#     @staticmethod
#     async def to_google(state: AgentState):
#         logger.info(f"Performing to_google action: {state}")
#         try:
#             page = state["page"]
#             await page.goto("https://www.google.com/")
#             return "Navigated to google.com."
#         except Exception as e:
#             logger.error(f"Error in to_google action: {str(e)}")
#             raise RuntimeError(f"Error in to_google action: {str(e)}")

#     @chain_decorator
#     async def mark_page(self, page):
#         logger.info(f"Marking the page: {page}")
#         try:
#             await page.evaluate(self.mark_page_script)
#             for _ in range(10):
#                 try:
#                     bboxes = await page.evaluate("markPage()")
#                     break
#                 except Exception:
#                     await asyncio.sleep(3)
#             screenshot = await page.screenshot()
#             await page.evaluate("unmarkPage()")
#             return {
#                 "img": base64.b64encode(screenshot).decode(),
#                 "bboxes": bboxes,
#             }
#         except Exception as e:
#             logger.error(f"Error in mark_page: {str(e)}")
#             raise RuntimeError(f"Error in mark_page: {str(e)}")

#     async def annotate(self, state):
#         logger.info(f"Annotating the page: {state}")
#         try:
#             marked_page = await self.mark_page(state["page"])
#             logger.info(f"Annotated page: {marked_page}")
#             return {**state, **marked_page}
#         except Exception as e:
#             logger.error(f"Error in annotate: {str(e)}")
#             raise RuntimeError(f"Error in annotate: {str(e)}")

#     @staticmethod
#     def format_descriptions(state):
#         logger.info(f"Formatting descriptions: {state}")
#         try:
#             labels = []
#             for i, bbox in enumerate(state["bboxes"]):
#                 text = bbox.get("ariaLabel") or ""
#                 if not text.strip():
#                     text = bbox["text"]
#                 el_type = bbox.get("type")
#                 labels.append(f'{i} (<{el_type}/>): "{text}"')
#             bbox_descriptions = "\nValid Bounding Boxes:\n" + "\n".join(labels)
#             return {**state, "bbox_descriptions": bbox_descriptions}
#         except Exception as e:
#             logger.error(f"Error in format_descriptions: {str(e)}")
#             raise RuntimeError(f"Error in format_descriptions: {str(e)}")

#     @staticmethod
#     def parse(text: str) -> dict:
#         logger.info(f"Parsing: {text}")
#         try:
#             action_prefix = "Action: "
#             if not text.strip().split("\n")[-1].startswith(action_prefix):
#                 return {"action": "retry", "args": f"Could not parse LLM Output: {text}"}
#             action_block = text.strip().split("\n")[-1]

#             action_str = action_block[len(action_prefix):]
#             split_output = action_str.split(" ", 1)
#             if len(split_output) == 1:
#                 action, action_input = split_output[0], None
#             else:
#                 action, action_input = split_output
#             action = action.strip()
#             if action_input is not None:
#                 action_input = [inp.strip().strip("[]") for inp in action_input.strip().split(";")]
#             return {"action": action, "args": action_input}
#         except Exception as e:
#             logger.error(f"Error in parse: {str(e)}")
#             raise RuntimeError(f"Error in parse: {str(e)}")

#     @staticmethod
#     def update_scratchpad(state: AgentState):
#         logger.info(f"Updating scratchpad: {state}")
#         try:
#             old = state.get("scratchpad")
#             if old:
#                 txt = old[0].content
#                 last_line = txt.rsplit("\n", 1)[-1]
#                 step = int(re.match(r"\d+", last_line).group()) + 1
#             else:
#                 txt = "Previous action observations:\n"
#                 step = 1
#             txt += f"\n{step}. {state['observation']}"

#             return {**state, "scratchpad": [SystemMessage(content=txt)]}
#         except Exception as e:
#             logger.error(f"Error in update_scratchpad: {str(e)}")
#             raise RuntimeError(f"Error in update_scratchpad: {str(e)}")

#     @staticmethod
#     def select_tool(state: AgentState):
#         logger.info(f"Selecting tool: {state}")
#         try:
#             action = state["prediction"]["action"]
#             if action == "ANSWER":
#                 return END
#             if action == "retry":
#                 return "agent"
#             return action
#         except Exception as e:
#             logger.error(f"Error in select_tool: {str(e)}")
#             raise RuntimeError(f"Error in select_tool: {str(e)}")

#     async def call_agent(self, question: str, page, max_steps: int = 150):
#         logger.info(f"Calling agent with question: {question}")
#         try:
#             event_stream = self.graph.astream(
#                 {
#                     "page": page,
#                     "input": question,
#                     "scratchpad": [],
#                 },
#                 {
#                     "recursion_limit": max_steps,
#                 },
#             )
#             final_answer = None
#             steps = []
#             async for event in event_stream:
#                 if "agent" not in event:
#                     continue
#                 pred = event["agent"].get("prediction") or {}
#                 action = pred.get("action")
#                 action_input = pred.get("args")
#                 display.clear_output(wait=False)
#                 steps.append(f"{len(steps) + 1}. {action}: {action_input}")
#                 print("\n".join(steps))
#                 display.display(display.Image(base64.b64decode(event["agent"]["img"])))
#                 if "ANSWER" in action:
#                     final_answer = action_input[0]
#                     break
#             return final_answer
#         except Exception as e:
#             logger.error(f"Error in call_agent: {str(e)}")
#             raise RuntimeError(f"Error in call_agent: {str(e)}")

#     async def execute(self, **kwargs):
#         logger.info(f"Executing with kwargs: {kwargs}")
#         try:
#             web_browser = WebBrowser()
#             browser = await async_playwright().start()
#             browser = await browser.chromium.launch(headless=False, args=None)
#             page = await browser.new_page()
#             _ = await page.goto("https://www.google.com")

#             # Example usage
#             res = await web_browser.call_agent(kwargs, page)
#             print(f"Final response: {res}")
#         except Exception as e:
#             logger.error(f"Error in execute: {str(e)}")
#             raise RuntimeError(f"Error in execute: {str(e)}")

# async def main():
#     try:
#         web_browser = WebBrowser()
#         browser = await async_playwright().start()
#         browser = await browser.chromium.launch(headless=False, args=None)
#         page = await browser.new_page()
#         _ = await page.goto("https://www.google.com")

#         # Example usage
#         res = await web_browser.execute("Could you explain the WebBrowser paper (on arxiv)?", page)
#         print(f"Final response: {res}")

#         # Add more example calls here if needed

#         await browser.close()
#     except Exception as e:
#         logger.error(f"Error in main: {str(e)}")
#         raise RuntimeError(f"Error in main: {str(e)}")

# if __name__ == "__main__":
#     asyncio.run(main())


import os
from getpass import getpass
import asyncio
import platform
import base64
from typing import List, Optional
from typing_extensions import TypedDict
import re
import time

# LangChain and related imports
from langchain_core.messages import BaseMessage, SystemMessage
from langchain import hub
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, chain as chain_decorator
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableLambda

# Playwright import
from playwright.async_api import Page, async_playwright

# IPython import (if needed)
from IPython import display


# Local imports
from utils.logger import logger

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict
import time
from difflib import SequenceMatcher

import json
import openai

import os
from getpass import getpass
import asyncio
import platform
import base64
from typing import List, Optional
from typing_extensions import TypedDict
import re
import time

# LangChain and related imports
from langchain_core.messages import BaseMessage, SystemMessage
from langchain import hub
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, chain as chain_decorator
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableLambda

# Playwright import
from playwright.async_api import Page, async_playwright

# IPython import (if needed)
from IPython import display

from difflib import SequenceMatcher

# Local imports
from utils.logger import logger

def _getpass(env_var: str):
    if not os.environ.get(env_var):
        os.environ[env_var] = getpass(f"{env_var}=")


_getpass("OPENAI_API_KEY")

class BBox(TypedDict):
    x: float
    y: float
    text: str
    type: str
    ariaLabel: str


class Prediction(TypedDict):
    action: str
    args: Optional[List[str]]


# This represents the state of the agent
# as it proceeds through execution
class AgentState(TypedDict):
    page: Page  # The Playwright web page lets us interact with the web environment
    input: str  # User request
    img: str  # b64 encoded screenshot
    bboxes: List[BBox]  # The bounding boxes from the browser annotation function
    prediction: Prediction  # The Agent's output
    # A system message (or messages) containing the intermediate steps
    scratchpad: List[BaseMessage]
    observation: str  # The most recent response from a tool

async def click(state: AgentState):
    logger.info(f"Clicking: {state}")
    try:
        # - Click [Numerical_Label]
        page = state["page"]
        click_args = state["prediction"]["args"]
        if click_args is None or len(click_args) != 1:
            return f"Failed to click bounding box labeled as number {click_args}"
        bbox_id = click_args[0]
        bbox_id = int(bbox_id)
        try:
            bbox = state["bboxes"][bbox_id]
        except Exception:
            return f"Error: no bbox for : {bbox_id}"
        x, y = bbox["x"], bbox["y"]
        await page.mouse.click(x, y)
        # TODO: In the paper, they automatically parse any downloaded PDFs
        # We could add something similar here as well and generally
        # improve response format.
        return f"Clicked {bbox_id}"
    except Exception as e:
        logger.error(f"Error in click: {str(e)}")
        raise RuntimeError(f"Error in click: {str(e)}")


async def type_text(state: AgentState):
    logger.info(f"Typing text: {state}")
    try:
        page = state["page"]
        type_args = state["prediction"]["args"]
        if type_args is None or len(type_args) != 2:
            return (
                f"Failed to type in element from bounding box labeled as number {type_args}"
            )
        bbox_id = type_args[0]
        bbox_id = int(bbox_id)
        bbox = state["bboxes"][bbox_id]
        x, y = bbox["x"], bbox["y"]
        text_content = type_args[1]
        await page.mouse.click(x, y)
        # Check if MacOS
        select_all = "Meta+A" if platform.system() == "Darwin" else "Control+A"
        await page.keyboard.press(select_all)
        await page.keyboard.press("Backspace")
        await page.keyboard.type(text_content)
        await page.keyboard.press("Enter")
        return f"Typed {text_content} and submitted"
    except Exception as e:
        logger.error(f"Error in type_text: {str(e)}")
        raise RuntimeError(f"Error in type_text: {str(e)}")

async def scroll(state: AgentState):
    logger.info(f"Scrolling: {state}")
    try:
        page = state["page"]
        scroll_args = state["prediction"]["args"]
        if scroll_args is None or len(scroll_args) != 2:
            return "Failed to scroll due to incorrect arguments."

        target, direction = scroll_args

        if target.upper() == "WINDOW":
            # Not sure the best value for this:
            scroll_amount = 500
            scroll_direction = (
                -scroll_amount if direction.lower() == "up" else scroll_amount
            )
            await page.evaluate(f"window.scrollBy(0, {scroll_direction})")
        else:
            # Scrolling within a specific element
            scroll_amount = 200
            target_id = int(target)
            bbox = state["bboxes"][target_id]
            x, y = bbox["x"], bbox["y"]
            scroll_direction = (
                -scroll_amount if direction.lower() == "up" else scroll_amount
            )
            await page.mouse.move(x, y)
            await page.mouse.wheel(0, scroll_direction)

        return f"Scrolled {direction} in {'window' if target.upper() == 'WINDOW' else 'element'}"
    except Exception as e:
        logger.error(f"Error in scroll: {str(e)}")
        raise RuntimeError(f"Error in scroll: {str(e)}")

async def wait(state: AgentState):
    logger.info(f"Waiting: {state}")
    try:
        sleep_time = 5
        await asyncio.sleep(sleep_time)
        return f"Waited for {sleep_time}s."
    except Exception as e:
        logger.error(f"Error in wait: {str(e)}")
        raise RuntimeError(f"Error in wait: {str(e)}")

async def go_back(state: AgentState):
    logger.info(f"Going back: {state}")
    try:
        page = state["page"]
        await page.go_back()
        return f"Navigated back a page to {page.url}."
    except Exception as e:
        logger.error(f"Error in go_back: {str(e)}")
        raise RuntimeError(f"Error in go_back: {str(e)}")

async def to_google(state: AgentState):
    logger.info(f"Navigating to google: {state}")
    try:
        page = state["page"]
        await page.goto("https://www.google.com/")
        return "Navigated to google.com."
    except Exception as e:
        logger.error(f"Error in to_google: {str(e)}")
        raise RuntimeError(f"Error in to_google: {str(e)}")

with open(f"./tools/mark_page.js") as f:
    logger.info(f"Marking page: {f}")
    try:
        mark_page_script = f.read()
    except Exception as e:
        logger.error(f"Error in mark_page: {str(e)}")
        raise RuntimeError(f"Error in mark_page: {str(e)}")


@chain_decorator
async def mark_page(page):
    logger.info(f"Marking page: {page}")
    try:
        # Check if the page is still valid
        if page.is_closed():
            logger.error("The page is already closed.")
            return {"img": None, "bboxes": []}

        await page.evaluate(mark_page_script)
        for _ in range(10):
            try:
                bboxes = await page.evaluate("markPage()")
                break
            except Exception:
                # May be loading...
                asyncio.sleep(3)
        screenshot = await page.screenshot()
        # Ensure the bboxes don't follow us around
        await page.evaluate("unmarkPage()")
        return {
            "img": base64.b64encode(screenshot).decode(),
            "bboxes": bboxes,
        }
    except Exception as e:
        logger.error(f"Error in mark_page: {str(e)}")
        raise RuntimeError(f"Error in mark_page: {str(e)}")

async def annotate(state):
    logger.info(f"Annotating: {state}")
    try:
        marked_page = await mark_page.with_retry().ainvoke(state["page"])
        return {**state, **marked_page}
    except Exception as e:
        logger.error(f"Error in annotate: {str(e)}")
        raise RuntimeError(f"Error in annotate: {str(e)}")

def format_descriptions(state):
    logger.info(f"Formatting descriptions: {state}")
    try:
        labels = []
        for i, bbox in enumerate(state["bboxes"]):
            text = bbox.get("ariaLabel") or ""
            if not text.strip():
                text = bbox["text"]
            el_type = bbox.get("type")
            labels.append(f'{i} (<{el_type}/>): "{text}"')
        bbox_descriptions = "\nValid Bounding Boxes:\n" + "\n".join(labels)
        return {**state, "bbox_descriptions": bbox_descriptions}
    except Exception as e:
        logger.error(f"Error in format_descriptions: {str(e)}")
        raise RuntimeError(f"Error in format_descriptions: {str(e)}")

def parse(text: str) -> dict:
    logger.info(f"Parsing: {text}")
    try:
        action_prefix = "Action: "
        if not text.strip().split("\n")[-1].startswith(action_prefix):
            return {"action": "retry", "args": f"Could not parse LLM Output: {text}"}
        action_block = text.strip().split("\n")[-1]

        action_str = action_block[len(action_prefix) :]
        split_output = action_str.split(" ", 1)
        if len(split_output) == 1:
            action, action_input = split_output[0], None
        else:
            action, action_input = split_output
        action = action.strip()
        if action_input is not None:
            action_input = [
                inp.strip().strip("[]") for inp in action_input.strip().split(";")
            ]
        return {"action": action, "args": action_input}
    except Exception as e:
        logger.error(f"Error in parse: {str(e)}")
        raise RuntimeError(f"Error in parse: {str(e)}")

prompt = hub.pull("wfh/web-voyager")

llm = ChatOpenAI(model="gpt-4o-mini", max_tokens=4096)
agent = annotate | RunnablePassthrough.assign(
    prediction=format_descriptions | prompt | llm | StrOutputParser() | parse
)

def update_scratchpad(state: AgentState):
    # this image prompt template
    logger.info(f"Updating scratchpad: {state}")
    try:
        old = state.get("scratchpad")
        if old:
            txt = old[0].content
            last_line = txt.rsplit("\n", 1)[-1]
            step = int(re.match(r"\d+", last_line).group()) + 1
        else:
            txt = "Previous action observations:\n"
            step = 1
        txt += f"\n{step}. {state['observation']}"
        return {**state, "scratchpad": [SystemMessage(content=txt)]}
    except Exception as e:
        logger.error(f"Error in update_scratchpad: {str(e)}")
        raise RuntimeError(f"Error in update_scratchpad: {str(e)}")
        

graph_builder = StateGraph(AgentState)


graph_builder.add_node("agent", agent)
graph_builder.add_edge(START, "agent")

graph_builder.add_node("update_scratchpad", update_scratchpad)
graph_builder.add_edge("update_scratchpad", "agent")

tools = {
    "Click": click,
    "Type": type_text,
    "Scroll": scroll,
    "Wait": wait,
    "GoBack": go_back,
    "Google": to_google,
}


for node_name, tool in tools.items():
    graph_builder.add_node(
        node_name,
        # The lambda ensures the function's string output is mapped to the "observation"
        # key in the AgentState
        RunnableLambda(tool) | (lambda observation: {"observation": observation}),
    )
    # Always return to the agent (by means of the update-scratchpad node)
    graph_builder.add_edge(node_name, "update_scratchpad")


def select_tool(state: AgentState):
    # Any time the agent completes, this function
    # is called to route the output to a tool or
    # to the end user.
    action = state["prediction"]["action"]
    if action == "ANSWER":
        return END
    if action == "retry":
        return "agent"
    return action

graph_builder.add_conditional_edges("agent", select_tool)

graph = graph_builder.compile()

class WebBrowser:
    def __init__(self, **kwargs):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    async def initialize(self):
        logger.info("Initializing browser")
        if not self.page:
            try:
                # Launch the browser
                self.playwright = await async_playwright().start()
                self.browser = await self.playwright.chromium.launch(headless=False, args=None)
                self.context = await self.browser.new_context()
                self.page = await self.browser.new_page()
                await self.page.goto("https://www.google.com")
                logger.info("Browser initialized and navigated to Google.")
            except Exception as e:
                logger.error(f"Error in initialize_browser: {str(e)}")
                await self.cleanup()
                raise

    async def cleanup(self):
        if self.page:
            await self.page.close()
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()



    async def call_agent(self, question: str, max_steps: int = 50):
        logger.info(f"Calling agent with question: {question}")
        try:
            event_stream = graph.astream(
                {
                    "page": self.page,
                    "input": question,
                    "scratchpad": [],
                },
                {
                    "recursion_limit": max_steps,
                },
            )
            final_answer = None
            steps = []
            async for event in event_stream:
                if "agent" not in event:
                    continue
                pred = event["agent"].get("prediction") or {}
                action = pred.get("action")
                action_input = pred.get("args")
                display.clear_output(wait=False)
                steps.append(f"{len(steps) + 1}. {action}: {action_input}")
                print("\n".join(steps))
                display.display(display.Image(base64.b64decode(event["agent"]["img"])))
                if "ANSWER" in action:
                    final_answer = action_input[0]
                    break
            return final_answer
        except Exception as e:
            logger.error(f"Error in call_agent: {str(e)}")
            raise RuntimeError(f"Error in call_agent: {str(e)}")

    async def execute(self, **kwargs):
        logger.info(f"Executing with question: {kwargs}")
        try:
            await self.initialize()
            if not self.page or self.page.is_closed():
                raise RuntimeError("Page is not initialized or has been closed")
            response = await self.call_agent(kwargs["description"])
            logger.info(f"Response: {response}")
            logger.info(f"Page: {self.page}")
            return response
        except Exception as e:
            logger.error(f"Error in execute: {str(e)}")
            raise RuntimeError(f"Error in execute: {str(e)}")
        finally:
            # Optionally, you can close the browser here if you want to clean up after execution
            # await self.browser.close()
            pass  # Keep the browser open for further use

# Usage example
async def main():
    web_browser = WebBrowser()
    response = await web_browser.execute("watch andrej karpathy make more video part 1 and part 2")
    logger.info(response)

if __name__ == "__main__":
    asyncio.run(main())

# def _getpass(env_var: str):
#     if not os.environ.get(env_var):
#         os.environ[env_var] = getpass(f"{env_var}=")


# _getpass("OPENAI_API_KEY")

# class BBox(TypedDict):
#     x: float
#     y: float
#     text: str
#     type: str
#     ariaLabel: str


# class Prediction(TypedDict):
#     action: str
#     args: Optional[List[str]]


# # This represents the state of the agent
# # as it proceeds through execution
# class AgentState(TypedDict):
#     page: Page  # The Playwright web page lets us interact with the web environment
#     input: str  # User request
#     img: str  # b64 encoded screenshot
#     bboxes: List[BBox]  # The bounding boxes from the browser annotation function
#     prediction: Prediction  # The Agent's output
#     # A system message (or messages) containing the intermediate steps
#     scratchpad: List[BaseMessage]
#     observation: str  # The most recent response from a tool
#     task_objective: str
#     subtasks: List[Dict[str, str]]
#     current_subtask: int
#     action_history: List[str]
#     start_time: float

# async def click(state: AgentState):
#     logger.info(f"Clicking: {state}")
#     try:
#         # - Click [Numerical_Label]
#         page = state["page"]
#         click_args = state["prediction"]["args"]
#         if click_args is None or len(click_args) != 1:
#             return f"Failed to click bounding box labeled as number {click_args}"
#         bbox_id = click_args[0]
#         bbox_id = int(bbox_id)
#         try:
#             bbox = state["bboxes"][bbox_id]
#         except Exception:
#             return f"Error: no bbox for : {bbox_id}"
#         x, y = bbox["x"], bbox["y"]
#         await page.mouse.click(x, y)
#         # TODO: In the paper, they automatically parse any downloaded PDFs
#         # We could add something similar here as well and generally
#         # improve response format.
#         return f"Clicked {bbox_id}"
#     except Exception as e:
#         logger.error(f"Error in click: {str(e)}")
#         raise RuntimeError(f"Error in click: {str(e)}")


# async def type_text(state: AgentState):
#     logger.info(f"Typing text: {state}")
#     try:
#         page = state["page"]
#         type_args = state["prediction"]["args"]
#         if type_args is None or len(type_args) != 2:
#             return (
#                 f"Failed to type in element from bounding box labeled as number {type_args}"
#             )
#         bbox_id = type_args[0]
#         bbox_id = int(bbox_id)
#         bbox = state["bboxes"][bbox_id]
#         x, y = bbox["x"], bbox["y"]
#         text_content = type_args[1]
#         await page.mouse.click(x, y)
#         # Check if MacOS
#         select_all = "Meta+A" if platform.system() == "Darwin" else "Control+A"
#         await page.keyboard.press(select_all)
#         await page.keyboard.press("Backspace")
#         await page.keyboard.type(text_content)
#         await page.keyboard.press("Enter")
#         return f"Typed {text_content} and submitted"
#     except Exception as e:
#         logger.error(f"Error in type_text: {str(e)}")
#         raise RuntimeError(f"Error in type_text: {str(e)}")

# async def scroll(state: AgentState):
#     logger.info(f"Scrolling: {state}")
#     try:
#         page = state["page"]
#         scroll_args = state["prediction"]["args"]
#         if scroll_args is None or len(scroll_args) != 2:
#             return "Failed to scroll due to incorrect arguments."

#         target, direction = scroll_args

#         if target.upper() == "WINDOW":
#             # Not sure the best value for this:
#             scroll_amount = 500
#             scroll_direction = (
#                 -scroll_amount if direction.lower() == "up" else scroll_amount
#             )
#             await page.evaluate(f"window.scrollBy(0, {scroll_direction})")
#         else:
#             # Scrolling within a specific element
#             scroll_amount = 200
#             target_id = int(target)
#             bbox = state["bboxes"][target_id]
#             x, y = bbox["x"], bbox["y"]
#             scroll_direction = (
#                 -scroll_amount if direction.lower() == "up" else scroll_amount
#             )
#             await page.mouse.move(x, y)
#             await page.mouse.wheel(0, scroll_direction)

#         return f"Scrolled {direction} in {'window' if target.upper() == 'WINDOW' else 'element'}"
#     except Exception as e:
#         logger.error(f"Error in scroll: {str(e)}")
#         raise RuntimeError(f"Error in scroll: {str(e)}")

# async def wait(state: AgentState):
#     logger.info(f"Waiting: {state}")
#     try:
#         sleep_time = 5
#         await asyncio.sleep(sleep_time)
#         return f"Waited for {sleep_time}s."
#     except Exception as e:
#         logger.error(f"Error in wait: {str(e)}")
#         raise RuntimeError(f"Error in wait: {str(e)}")

# async def go_back(state: AgentState):
#     logger.info(f"Going back: {state}")
#     try:
#         page = state["page"]
#         await page.go_back()
#         return f"Navigated back a page to {page.url}."
#     except Exception as e:
#         logger.error(f"Error in go_back: {str(e)}")
#         raise RuntimeError(f"Error in go_back: {str(e)}")

# async def to_google(state: AgentState):
#     logger.info(f"Navigating to google: {state}")
#     try:
#         page = state["page"]
#         await page.goto("https://www.google.com/")
#         return "Navigated to google.com."
#     except Exception as e:
#         logger.error(f"Error in to_google: {str(e)}")
#         raise RuntimeError(f"Error in to_google: {str(e)}")

# with open(f"./tools/mark_page.js") as f:
#     logger.info(f"Marking page: {f}")
#     try:
#         mark_page_script = f.read()
#     except Exception as e:
#         logger.error(f"Error in mark_page: {str(e)}")
#         raise RuntimeError(f"Error in mark_page: {str(e)}")


# @chain_decorator
# async def mark_page(page):
#     logger.info(f"Marking page: {page}")
#     try:
#         # Check if the page is still valid
#         if page.is_closed():
#             logger.error("The page is already closed.")
#             return {"img": None, "bboxes": []}

#         await page.evaluate(mark_page_script)
#         for _ in range(10):
#             try:
#                 bboxes = await page.evaluate("markPage()")
#                 break
#             except Exception:
#                 # May be loading...
#                 asyncio.sleep(3)
#         screenshot = await page.screenshot()
#         # Ensure the bboxes don't follow us around
#         await page.evaluate("unmarkPage()")
#         return {
#             "img": base64.b64encode(screenshot).decode(),
#             "bboxes": bboxes,
#         }
#     except Exception as e:
#         logger.error(f"Error in mark_page: {str(e)}")
#         raise RuntimeError(f"Error in mark_page: {str(e)}")

# async def annotate(state):
#     logger.info(f"Annotating: {state}")
#     try:
#         marked_page = await mark_page.with_retry().ainvoke(state["page"])
#         return {**state, **marked_page}
#     except Exception as e:
#         logger.error(f"Error in annotate: {str(e)}")
#         raise RuntimeError(f"Error in annotate: {str(e)}")

# def format_descriptions(state):
#     logger.info(f"Formatting descriptions: {state}")
#     try:
#         labels = []
#         for i, bbox in enumerate(state["bboxes"]):
#             text = bbox.get("ariaLabel") or ""
#             if not text.strip():
#                 text = bbox["text"]
#             el_type = bbox.get("type")
#             labels.append(f'{i} (<{el_type}/>): "{text}"')
#         bbox_descriptions = "\nValid Bounding Boxes:\n" + "\n".join(labels)
#         return {**state, "bbox_descriptions": bbox_descriptions}
#     except Exception as e:
#         logger.error(f"Error in format_descriptions: {str(e)}")
#         raise RuntimeError(f"Error in format_descriptions: {str(e)}")

# def parse(text: str) -> dict:
#     logger.info(f"Parsing: {text}")
#     try:
#         action_prefix = "Action: "
#         if not text.strip().split("\n")[-1].startswith(action_prefix):
#             return {"action": "retry", "args": f"Could not parse LLM Output: {text}"}
#         action_block = text.strip().split("\n")[-1]

#         action_str = action_block[len(action_prefix) :]
#         split_output = action_str.split(" ", 1)
#         if len(split_output) == 1:
#             action, action_input = split_output[0], None
#         else:
#             action, action_input = split_output
#         action = action.strip()
#         if action_input is not None:
#             action_input = [
#                 inp.strip().strip("[]") for inp in action_input.strip().split(";")
#             ]
#         return {"action": action, "args": action_input}
#     except Exception as e:
#         logger.error(f"Error in parse: {str(e)}")
#         raise RuntimeError(f"Error in parse: {str(e)}")

# prompt = hub.pull("wfh/web-voyager")

# llm = ChatOpenAI(model="gpt-4o-mini", max_tokens=4096)
# agent = annotate | RunnablePassthrough.assign(
#     prediction=format_descriptions | prompt | llm | StrOutputParser() | parse
# )

# def update_scratchpad(state: AgentState):
#     # this image prompt template
#     logger.info(f"Updating scratchpad: {state}")
#     try:
#         old = state.get("scratchpad")
#         if old:
#             txt = old[0].content
#             last_line = txt.rsplit("\n", 1)[-1]
#             step = int(re.match(r"\d+", last_line).group()) + 1
#         else:
#             txt = "Previous action observations:\n"
#             step = 1
#         txt += f"\n{step}. {state['observation']}"
#         return {**state, "scratchpad": [SystemMessage(content=txt)]}
#     except Exception as e:
#         logger.error(f"Error in update_scratchpad: {str(e)}")
#         raise RuntimeError(f"Error in update_scratchpad: {str(e)}")
        
# graph_builder = StateGraph(AgentState)

# tools = {
#     "Click": click,
#     "Type": type_text,
#     "Scroll": scroll,
#     "Wait": wait,
#     "GoBack": go_back,
#     "Google": to_google,
# }

# for node_name, tool in tools.items():
#     graph_builder.add_node(
#         node_name,
#         # The lambda ensures the function's string output is mapped to the "observation"
#         # key in the AgentState
#         RunnableLambda(tool) | (lambda observation: {"observation": observation}),
#     )
#     # Always return to the agent (by means of the update-scratchpad node)
#     graph_builder.add_edge(node_name, "update_scratchpad")


# def select_tool(state: AgentState):
#     # Any time the agent completes, this function
#     # is called to route the output to a tool or
#     # to the end user.
#     action = state["prediction"]["action"]
#     if action == "ANSWER":
#         return END
#     if action == "retry":
#         return "agent"
#     return action



# def calculate_relevance(task_description: str, page_content: str) -> float:
#     logger.info(f"Calculating relevance: {task_description}")
#     try:
#         vectorizer = TfidfVectorizer()
#         tfidf_matrix = vectorizer.fit_transform([task_description, page_content])
#         return cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
#     except Exception as e:
#         logger.error(f"Error in calculate_relevance: {str(e)}")
#         raise RuntimeError(f"Error in calculate_relevance: {str(e)}")

# def break_down_task(task: str) -> List[Dict[str, str]]:
#     logger.info(f"Breaking down task: {task}")
#     try:
#         try:
#             # Placeholder for task breakdown logic
#             prompt = f"""Create an array of subtasks by breaking down the following task:
#             {task}

#             Rules:
#             1. The subtasks should be as small as possible and as large as needed.
#             2. The subtasks should be independent of each other.
#             3. The subtasks should be related to the main task.


#             Example of a valid response for {task}:

#             ```json
#             [
#                 {{"description": "Search for the topic", "status": "pending"}},
#                 {{"description": "Find relevant links", "status": "pending"}},
#                 {{"description": "Extract key information", "status": "pending"}},
#                 {{"description": "Summarize findings", "status": "pending"}}
#             ]
#             ```
#             Invalid responses will be rejected. Strictly return only the JSON array of micro actions that adhere to the above rules and use only the methods and parameters available in the provided tool code.

#             """
#             try:    
#                 # Call OpenAI API to get the micro actions
#                 response = openai.chat.completions.create(
#                     model="gpt-4o-mini",
#                     messages=[
#                         {"role": "system", "content": "You are a precise assistant that generates subactions based on complex actions."},
#                         {"role": "user", "content": prompt}
#                     ],
#                     max_tokens=1000,
#                     temperature=0.7  # Adjust this value to control randomness (0.0 for deterministic, 1.0 for more random)
#                 )
#                 logger.debug(f"Subtasks response: {response}")
#             except Exception as e:
#                 logger.error(f"Error in break_down_task: {str(e)}")
#                 raise RuntimeError(f"Error in break_down_task: {str(e)}")

#             subtasks_response = response.choices[0].message.content.strip()
#             logger.debug(f"Raw subtasks response: {subtasks_response}")
#         except Exception as e:
#             logger.error(f"Error in break_down_task: {str(e)}")
#             raise RuntimeError(f"Error in break_down_task: {str(e)}")

#         try:
#             json_match = re.search(r'```json(.*?)```', subtasks_response, re.DOTALL)
#             if json_match:
#                 subtasks_json = json_match.group(1).strip()
#             elif subtasks_response.startswith('['):
#                 subtasks_json = subtasks_response
#             else:
#                 logger.error("No valid JSON found in the response.")
#                 return {"error": "No valid JSON found in the response."}
#             logger.debug(f"Subtasks JSON: {subtasks_json}")

#             subtasks_json = json.loads(subtasks_json)
#         except Exception as e:
#             logger.error(f"Error in break_down_task: {str(e)}")
#             raise RuntimeError(f"Error in break_down_task: {str(e)}")
#         logger.debug(f"Subtasks JSON: {subtasks_json}")
#         subtasks = []
#         for subtask in subtasks_json:
#             try:
#                 subtask_obj = {
#                     "description": subtask["description"],
#                     "status": "pending",
#                 }
#                 subtasks.append(subtask_obj)
#             except Exception as e:
#                 logger.error(f"Error in break_down_task: {str(e)}")
#                 raise RuntimeError(f"Error in break_down_task: {str(e)}")
#         logger.debug(f"Subtasks: {subtasks}")
#         return subtasks
#     except Exception as e:
#         logger.error(f"Error in break_down_task: {str(e)}")
#         raise RuntimeError(f"Error in break_down_task: {str(e)}")

# @chain_decorator
# async def focused_agent(state: AgentState):
#     logger.info(f"Focused agent: {state}")
#     try:
#         # Check for timeout
#         if time.time() - state["start_time"] > 300:  # 5 minutes timeout
#             return {"action": "ANSWER", "args": ["Execution time exceeded. Stopping."]}

#         # Check if we're stuck in a loop
#         if len(state["action_history"]) >= 3 and len(set(state["action_history"][-3:])) == 1:
#             return refocus_action(state)

#         # Check relevance
#         page_content = await state["page"].content()
#         relevance = calculate_relevance(state["task_objective"], page_content)
        
#         if relevance < 0.3:  # Adjust threshold as needed
#             return refocus_action(state)
        
#         # Check subtask completion
#         if state["subtasks"][state["current_subtask"]]["status"] == "completed":
#             state["current_subtask"] += 1
#             if state["current_subtask"] >= len(state["subtasks"]):
#                 return {"action": "ANSWER", "args": ["Task completed successfully."]}
#         try:
#             # Proceed with regular agent action
#             result = await agent(state)
#             logger.debug(f"Result: {result}")
#         except Exception as e:
#             logger.error(f"Error in focused_agent: {str(e)}")
#             raise RuntimeError(f"Error in focused_agent: {str(e)}")
#         # Update action history
#         state["action_history"].append(result["action"])
        
#         # Update subtask status if needed
#         if "completed" in result["observation"].lower():
#             state["subtasks"][state["current_subtask"]]["status"] = "completed"
#         logger.debug(f"State: {state}")
#         logger.debug(f"Result: {result}")
#         return result
#     except Exception as e:
#         logger.error(f"Error in focused_agent: {str(e)}")
#         raise RuntimeError(f"Error in focused_agent: {str(e)}")

# def refocus_action(state: AgentState):
#     logger.info(f"Refocusing action: {state}")
#     try:
#         return {
#             "page": state["page"],  # Ensure all required fields are included
#             # "args": [f"Refocusing on task: {state['task_objective']}. Current subtask: {state['subtasks'][state['current_subtask']]['description']}"],
#             "input": state["input"],
#             "img": state["img"],
#             "bboxes": state["bboxes"],
#             "prediction": state["prediction"],
#             "scratchpad": state["scratchpad"],
#             "observation": state["observation"],
#             "task_objective": state["task_objective"],
#             "subtasks": state["subtasks"],
#             "current_subtask": state["current_subtask"],
#             "action_history": state["action_history"],
#             "start_time": state["start_time"],
#             "action": "REFOCUS"  # Indicate the action being taken
#         }
#     except Exception as e:
#         logger.error(f"Error in refocus_action: {str(e)}")
#         raise RuntimeError(f"Error in refocus_action: {str(e)}")



# # Add nodes
# graph_builder.add_node("focused_agent", focused_agent)
# graph_builder.add_node("agent", agent)  # Ensure this is defined
# graph_builder.add_node("update_scratchpad", update_scratchpad)

# # Add REFOCUS as a node
# graph_builder.add_node("REFOCUS", refocus_action)

# # Add edges
# graph_builder.add_edge(START, "focused_agent")  # Entry point to focused_agent
# graph_builder.add_edge("focused_agent", "agent")  # Focused agent calls the agent
# graph_builder.add_edge("update_scratchpad", "agent")  # Update scratchpad after agent action

# # Add conditional edges from focused_agent to tools
# graph_builder.add_conditional_edges(
#     "focused_agent",
#     lambda x: x["action"],
#     {
#         "Click": "Click",
#         "Type": "Type",
#         "Scroll": "Scroll",
#         "Wait": "Wait",
#         "GoBack": "GoBack",
#         "Google": "Google",
#         "REFOCUS": "REFOCUS",
#         "ANSWER": END
#     }
# )


# # # Add REFOCUS to tools
# # tools["REFOCUS"] = refocus_action


# # # Add edges from tools back to focused_agent
# # for tool in ["Click", "Type", "Scroll", "Wait", "GoBack", "Google", "REFOCUS"]:
# #     graph_builder.add_edge(tool, "update_scratchpad")

# graph = graph_builder.compile()

# class WebBrowser:
#     def __init__(self, **kwargs):
#         self.playwright = None
#         self.browser = None
#         self.context = None
#         self.page = None

#     async def initialize(self):
#         logger.info("Initializing browser")
#         if not self.page:
#             try:
#                 # Launch the browser
#                 self.playwright = await async_playwright().start()
#                 self.browser = await self.playwright.chromium.launch(headless=False, args=None)
#                 self.context = await self.browser.new_context()
#                 self.page = await self.browser.new_page()
#                 await self.page.goto("https://www.google.com")
#                 logger.info("Browser initialized and navigated to Google.")
#             except Exception as e:
#                 logger.error(f"Error in initialize_browser: {str(e)}")
#                 await self.cleanup()
#                 raise

#     async def cleanup(self):
#         if self.page:
#             await self.page.close()
#         if self.context:
#             await self.context.close()
#         if self.browser:
#             await self.browser.close()
#         if self.playwright:
#             await self.playwright.stop()



#     async def call_agent(self, question: str, max_steps: int = 50):
#         logger.info(f"Calling agent with question: {question}")
#         try:
#             event_stream = graph.astream(
#                 {
#                     "page": self.page,
#                     "input": question,
#                     "scratchpad": [],
#                 },
#                 {
#                     "recursion_limit": max_steps,
#                 },
#             )
#             final_answer = None
#             steps = []
#             async for event in event_stream:
#                 if "agent" not in event:
#                     continue
#                 pred = event["agent"].get("prediction") or {}
#                 action = pred.get("action")
#                 action_input = pred.get("args")
#                 display.clear_output(wait=False)
#                 steps.append(f"{len(steps) + 1}. {action}: {action_input}")
#                 print("\n".join(steps))
#                 display.display(display.Image(base64.b64decode(event["agent"]["img"])))
#                 if "ANSWER" in action:
#                     final_answer = action_input[0]
#                     break
#             return final_answer
#         except Exception as e:
#             logger.error(f"Error in call_agent: {str(e)}")
#             raise RuntimeError(f"Error in call_agent: {str(e)}")

#     async def execute(self, max_steps: int = 50, **kwargs):
#         logger.info(f"Executing with question: {kwargs['description']}")
#         try:
#             await self.initialize()
#             logger.info(f"Current page URL: {self.page.url if self.page else 'No page'}")  # Log current page state
#             if not self.page or self.page.is_closed():
#                 logger.error("Page is not initialized or has been closed")
#                 raise RuntimeError("Page is not initialized or has been closed")
            
#             subtasks = break_down_task(kwargs['description'])
#             initial_state = {
#                 "page": self.page,
#                 "input": kwargs['description'],
#                 "scratchpad": [],
#                 "task_objective": kwargs['description'],
#                 "subtasks": subtasks,
#                 "current_subtask": 0,
#                 "action_history": [],
#                 "start_time": time.time()
#             }
            
#             event_stream = graph.astream(
#                 initial_state,
#                 {"recursion_limit": max_steps}
#             )
            
#             final_answer = None
#             try:
#                 async for event in event_stream:
#                     if "focused_agent" not in event:
#                         logger.warn(f"No focused_agent in event: {event}")
#                         continue
#                     try:
#                         pred = event["focused_agent"].get("prediction") or {}
#                     except Exception as e:
#                         logger.error(f"Error in execute: {str(e)}")
#                         continue
#                     try:
#                         action = pred.get("action")
#                     except Exception as e:
#                         logger.error(f"Error in execute: {str(e)}")
#                         continue
#                     try:
#                         action_input = pred.get("args")
#                         logger.debug(f"Action: {action}")
#                         logger.debug(f"Action input: {action_input}")
#                     except Exception as e:
#                         logger.error(f"Error in execute: {str(e)}")
#                         continue

                    
#                     # Example of setting action and input
#                     if action is None:
#                         action = "WAIT"  # Set a default action if None
#                     elif action_input is None:
#                         action_input = []  # Set a default input if None
#                     elif action == "REFOCUS":
#                         logger.info(f"Refocusing: {action_input[0]}")
#                         await self.page.goto("https://www.google.com")
#                         continue
                    
#                     if "ANSWER" in action:
#                         final_answer = action_input[0]
#                         break
#             except Exception as e:
#                 logger.error(f"Error in execute: {str(e)}")
#                 final_answer = f"Execution failed: {str(e)}"
#             finally:
#                 await self.cleanup()
            
#             return final_answer
#         except Exception as e:
#             logger.error(f"Error in execute: {str(e)}")
#             raise RuntimeError(f"Error in execute: {str(e)}")
#         finally:
#             # Optionally, you can close the browser here if you want to clean up after execution
#             # await self.browser.close()
#             pass  # Keep the browser open for further use


# # Usage example
# async def main():
#     web_browser = WebBrowser()
#     response = await web_browser.execute(description="watch andrej karpathy make more video part 1 and part 2")
#     logger.info(response)

# if __name__ == "__main__":
#     asyncio.run(main())