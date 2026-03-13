"""
DEPRECATED: This module is no longer active.
Use tools/web_browser.py instead.
This file is kept temporarily for reference and will be removed in a future cleanup.
"""
import warnings
warnings.warn(
    "This web browser implementation is deprecated. Use the active implementation in tools/web_browser.py instead.",
    DeprecationWarning,
    stacklevel=2,
)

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
from langchain_google_genai import ChatGoogleGenerativeAI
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


_getpass("GEMINI_API_KEY")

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
                await asyncio.sleep(3)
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

llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash-latest", max_tokens=4096)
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
    def __init__(self):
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
            response = await self.call_agent(kwargs['description'])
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



# import os
# from getpass import getpass
# import asyncio
# import platform
# import base64
# from typing import List, Optional, Any, AsyncGenerator, Callable, Dict, Iterator
# from typing_extensions import TypedDict
# import re
# import time

# # LangChain and related imports
# from langchain_core.messages import BaseMessage, SystemMessage
# from langchain import hub
# from langchain_core.output_parsers import StrOutputParser
# from langchain_core.runnables import RunnablePassthrough, chain as chain_decorator
# from langchain_core.runnables import RunnableLambda, RunnableGenerator
# # from langchain_openai import ChatOpenAI
# from langchain_google_genai import ChatGoogleGenerativeAI
# from langgraph.graph import END, START, StateGraph

# # Playwright import
# from playwright.async_api import Page, async_playwright

# # IPython import (if needed)
# from IPython import display


# # Local imports
# from utils.logger import logger

# import numpy as np
# from sklearn.feature_extraction.text import TfidfVectorizer
# from sklearn.metrics.pairwise import cosine_similarity
# from typing import List, Dict
# import time
# from difflib import SequenceMatcher


# def _getpass(env_var: str):
#     if not os.environ.get(env_var):
#         os.environ[env_var] = getpass(f"{env_var}=")


# _getpass("GEMINI_API_KEY")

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
#     page: Page
#     input: str
#     img: str
#     bboxes: List[BBox]
#     prediction: Prediction
#     scratchpad: List[BaseMessage]
#     observation: str
#     task_objective: str  # New field for storing the original task
#     subtasks: List[Dict[str, str]]  # New field for storing subtasks
#     current_subtask: int  # New field for tracking current subtask
#     action_history: List[str]  # New field for tracking action history
#     start_time: float  # New field for tracking task duration

# async def click(state: AgentState):
#     logger.info(f"Clicking: {state['page'].url}")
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
#     logger.info(f"Typing text: {state['page'].url}")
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
#     logger.info(f"Scrolling: {state['page'].url}")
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
#     logger.info(f"Waiting: {state['page'].url}")
#     try:
#         sleep_time = 5
#         await asyncio.sleep(sleep_time)
#         return f"Waited for {sleep_time}s."
#     except Exception as e:
#         logger.error(f"Error in wait: {str(e)}")
#         raise RuntimeError(f"Error in wait: {str(e)}")

# async def go_back(state: AgentState):
#     logger.info(f"Going back: {state['page'].url}")
#     try:
#         page = state["page"]
#         await page.go_back()
#         return f"Navigated back a page to {page.url}."
#     except Exception as e:
#         logger.error(f"Error in go_back: {str(e)}")
#         raise RuntimeError(f"Error in go_back: {str(e)}")

# async def to_google(state: AgentState):
#     logger.info(f"Navigating to google: {state['page'].url}")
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
#     logger.info(f"Marking page: {page.url}")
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
#     logger.info(f"Annotating: {state['page'].url}")
#     try:
#         # current_subtask_index = state["current_subtask"]
#         # current_subtask = state["subtasks"][current_subtask_index]

#         # state["current_subtask"] = current_subtask_index
#         logger.debug(f"Current subtask: {state['current_subtask']}")
#         marked_page = await mark_page.with_retry().ainvoke(state["page"])
#         return {**state, **marked_page}
#     except Exception as e:
#         logger.error(f"Error in annotate: {str(e)}")
#         raise RuntimeError(f"Error in annotate: {str(e)}")

# def format_descriptions(state):
#     logger.info(f"Formatting descriptions: {state['page'].url}")
#     try:
#         labels = []
#         for i, bbox in enumerate(state["bboxes"]):
#             text = bbox.get("ariaLabel") or ""
#             if not text.strip():
#                 text = bbox["text"]
#             el_type = bbox.get("type")
#             labels.append(f'{i} (<{el_type}/>): "{text}"')
#         bbox_descriptions = "\nValid Bounding Boxes:\n" + "\n".join(labels)
#         # task_info = f"\nCurrent Task Objective: {state['task_objective']}\n"
#         # task_info += f"Current Subtask: {state['subtasks'][state['current_subtask']]['description']}\n"
#         # return {**state, "bbox_descriptions": bbox_descriptions + task_info}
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
#         if action == "Refocus":
#            return {"action": "Refocus", "args": None}
#         return {"action": action, "args": action_input}
#     except Exception as e:
#         logger.error(f"Error in parse: {str(e)}")
#         raise RuntimeError(f"Error in parse: {str(e)}")

# def calculate_similarity(text1: str, text2: str) -> float:
#     logger.info(f"Calculating similarity: {text1} and {text2}")
#     try:
#         vectorizer = TfidfVectorizer()
#         tfidf_matrix = vectorizer.fit_transform([text1, text2])
#         return cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
#     except Exception as e:
#         logger.error(f"Error in calculate_similarity: {str(e)}")
#         raise RuntimeError(f"Error in calculate_similarity: {str(e)}")

# def is_task_relevant(state: AgentState) -> bool:
#     logger.info(f"Checking if task is relevant: {state}")
#     try:
#         page_content = state.get("observation", "")
#         similarity = calculate_similarity(state["task_objective"], page_content)
#         return similarity > 0.3  # Adjust this threshold as needed
#     except Exception as e:
#         logger.error(f"Error in is_task_relevant: {str(e)}")
#         raise RuntimeError(f"Error in is_task_relevant: {str(e)}")

# def break_into_subtasks(task: str) -> List[Dict[str, str]]:
#     logger.info(f"Breaking into subtasks: {task}")
#     try:
#         subtask_prompt = f"Break the following task into 3-5 subtasks: {task}"
#         subtask_response = llm.predict(subtask_prompt)
#         logger.debug(f"Subtask response: {subtask_response}")
#         # Split the response into lines and process each line
#         subtasks = []
#         for line in subtask_response.split('\n'):
#             stripped_line = line.strip()  # Strip leading and trailing whitespace
            
#             # Check if the line starts with a number and a period (e.g., "1. ", "2. ")
#             if stripped_line and (stripped_line[0].isdigit() and stripped_line[1] == '.'):
#                 subtasks.append({"description": stripped_line, "status": "pending"})
        
#         return subtasks
#     except Exception as e:
#         logger.error(f"Error in break_into_subtasks: {str(e)}")
#         raise RuntimeError(f"Error in break_into_subtasks: {str(e)}")

# prompt = hub.pull("wfh/web-voyager")

# task_focus_instructions = """
# Always keep the main task objective in mind. If you find yourself deviating from the task,
# use the Refocus action to get back on track. Break complex tasks into subtasks and focus on
# completing one subtask at a time.
# """
# prompt = prompt

# llm = ChatGoogleGenerativeAI(model="gemini-1.5-pro-latest", max_tokens=4096)
# agent = annotate | RunnablePassthrough.assign(
#     prediction=format_descriptions | prompt | llm | StrOutputParser() | parse
# )

# def update_scratchpad(state: AgentState):
#     # this image prompt template
#     logger.info(f"Updating scratchpad: {state['page'].url}")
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

# async def refocus(state: AgentState) -> AgentState:
#     logger.info(f"Refocusing on the original task: {state['page'].url}")
#     try:
#         current_subtask = state["subtasks"][state["current_subtask"]]
#         refocus_prompt = f"The current task is: {state['task_objective']}. We are working on the subtask: {current_subtask['description']}. Suggest a relevant search query to refocus on this task."
#         refocus_query = llm.predict(refocus_prompt)
#         page = state["page"]
#         await page.goto("https://www.google.com")
#         await page.fill('input[name="q"]', refocus_query)
#         await page.press('input[name="q"]', 'Enter')
#         state["observation"] = f"Refocused on the task. Searched for: {refocus_query}"
#         state["current_subtask"] = 0
#         if state["refocus_attempts"] is None:
#             state["refocus_attempts"] = 0
#         state["refocus_attempts"] += 1
#         return state
#     except Exception as e:
#         logger.error(f"Error in refocus: {str(e)}")
#         raise RuntimeError(f"Error in refocus: {str(e)}")  

# graph_builder = StateGraph(AgentState)


# graph_builder.add_node("agent", agent)
# graph_builder.add_edge(START, "agent")

# graph_builder.add_node("update_scratchpad", update_scratchpad)
# graph_builder.add_edge("update_scratchpad", "agent")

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

# graph_builder.add_conditional_edges("agent", select_tool)

# graph = graph_builder.compile()

# class WebBrowser:
#     def __init__(self):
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



#     async def call_agent(self, initial_state: Dict, max_steps: int = 50):
#         logger.info(f"Calling agent with state: {initial_state}")
#         try:
#             event_stream = graph.astream(
#                 initial_state,
#                 {
#                     "recursion_limit": max_steps,
#                 },
#             )
#             final_answer = None
#             steps = []
#             async for event in event_stream:
#                 logger.debug(f"Received event: {event}")  # Log the entire event for inspection
#                 if "agent" not in event:
#                     logger.warning(f"Unexpected message type: {type(event)} at position {event}")
#                     continue  # Skip unexpected messages
                
#                 state = event["agent"]
#                 pred = event["agent"].get("prediction") or {}
#                 action = pred.get("action")
#                 action_input = pred.get("args")
#                 # Check for task relevance

#                 logger.debug(f"State: {state}")
#                 logger.debug(f"pred: {pred}")
#                 logger.debug(f"action: {action}")
#                 logger.debug(f"action_input: {action_input}")

#                 try:
#                     if len(state["observation"]) > 0 and not is_task_relevant(state):
#                         logger.warning("Task deviation detected. Refocusing.")
#                         if state["refocus_attempts"] < 3:  # Limit refocus attempts
#                             state = await refocus(state)
#                             continue
#                         else:
#                             logger.warning("Max refocus attempts reached. Continuing with current path.")
#                 except Exception as e:
#                     logger.error(f"Error in task relevance check: {str(e)}")
#                     continue

#                 # Update action history
#                 state["action_history"].append(action)
                
#                 logger.debug(f"State: type: {type(state)}")

#                 # Check for subtask completion
#                 try:
#                     if action == "ANSWER":
#                         state["subtasks"][state["current_subtask"]]["status"] = "completed"
#                         state["current_subtask"] += 1
#                         if state["current_subtask"] >= len(state["subtasks"]):
#                             final_answer = action_input[0]
#                             break
#                         else:
#                             logger.info(f"Moving to next subtask: {state['subtasks'][state['current_subtask']]['description']}")
#                             continue  
#                 except Exception as e:
#                     logger.error(f"Error in subtask completion: {str(e)}")
#                     continue

                
#                 logger.debug(f"State subtasks: {state['subtasks']}")

#                 # Check for task completion or timeout
#                 elapsed_time = time.time() - state["start_time"]
#                 if elapsed_time > 300:  # 5 minutes timeout
#                     final_answer = action_input[0] if action_input else "Task timed out"
#                     break

#                 logger.debug(f"elapsed_time: {elapsed_time}")

#                 # Update subtasks
#                 subtasks = state.get("subtasks", [])
#                 logger.debug(f"Subtasks: {subtasks}")
#                 logger.debug(f"Current subtask: {state['current_subtask']}")
#                 subtasks[state["current_subtask"]]["status"] = "in_progress"
#                 logger.debug(f"Subtasks: {subtasks}")
#                 state["subtasks"] = subtasks

#                 logger.debug(f"State subtasks: {state['subtasks']}")
#                 logger.debug(f"State current_subtask: {state['current_subtask']}")

#                 display.clear_output(wait=False)

#                 logger.debug(f"action: {action}")
#                 logger.debug(f"action_input: {action_input}")
                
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
#         logger.info(f"Executing with question: {kwargs}")
#         try:
#             await self.initialize()
#             if not self.page or self.page.is_closed():
#                 raise RuntimeError("Page is not initialized or has been closed")
#             task_objective = kwargs['description']
#             subtasks = break_into_subtasks(task_objective)
#             initial_state = {
#                 "page": self.page,
#                 "input": task_objective,
#                 "scratchpad": [],
#                 "task_objective": task_objective,
#                 "subtasks": subtasks,
#                 "current_subtask": 0,
#                 "action_history": [],
#                 "start_time": time.time(),
#                 "refocus_attempts": 0,
#                 "observation": ""
#             }
#             response = await self.call_agent(initial_state)
#             logger.info(f"Response: {response}")
#             logger.info(f"Page: {self.page}")
#             return response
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
#     response = await web_browser.execute("watch andrej karpathy make more video part 1 and part 2")
#     logger.info(response)

# if __name__ == "__main__":
#     asyncio.run(main())

