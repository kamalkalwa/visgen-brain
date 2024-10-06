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
# from langchain_openai import ChatOpenAI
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

from langchain.prompts.chat import ChatPromptTemplate
from langchain.prompts.chat import SystemMessagePromptTemplate
from langchain.prompts.chat import MessagesPlaceholder
from langchain.prompts.chat import HumanMessagePromptTemplate
from langchain_core.prompts import PromptTemplate
from langchain_core.prompts import PromptTemplate
from langchain_core.prompts import PromptTemplate
from langchain_core.prompts.image import ImagePromptTemplate

from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type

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
        # scratchpad = state.get("scratchpad", [])
        # if isinstance(scratchpad, list) and len(scratchpad) > 0 and isinstance(scratchpad[0], tuple):
        #     scratchpad = scratchpad[0][1]  # Extract the content from the tuple
        return {
            **state,
            "bbox_descriptions": bbox_descriptions,
            # "scratchpad": scratchpad
        }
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

# try:
#     prompt = hub.pull("wfh/web-voyager")
# except Exception as e:
#     logger.error(f"Error pulling prompt: {str(e)}")
#     raise RuntimeError(f"Error pulling prompt: {str(e)}")

# OPENAI prompt
# prompt = ChatPromptTemplate(
#   messages=[
#     SystemMessagePromptTemplate(
#       prompt=[
#         PromptTemplate.from_template("Imagine you are a robot browsing the web, just like humans. Now you need to complete a task. In each iteration, you will receive an Observation that includes a screenshot of a webpage and some texts. This screenshot will\nfeature Numerical Labels placed in the TOP LEFT corner of each Web Element. Carefully analyze the visual\ninformation to identify the Numerical Label corresponding to the Web Element that requires interaction, then follow\nthe guidelines and choose one of the following actions:\n\n1. Click a Web Element.\n2. Delete existing content in a textbox and then type content.\n3. Scroll up or down.\n4. Wait \n5. Go back\n7. Return to google to start over.\n8. Respond with the final answer\n\nCorrespondingly, Action should STRICTLY follow the format:\n\n- Click [Numerical_Label] \n- Type [Numerical_Label]; [Content] \n- Scroll [Numerical_Label or WINDOW]; [up or down] \n- Wait \n- GoBack\n- Google\n- ANSWER; [content]\n\nKey Guidelines You MUST follow:\n\n* Action guidelines *\n1) Execute only one action per iteration.\n2) When clicking or typing, ensure to select the correct bounding box.\n3) Numeric labels lie in the top-left corner of their corresponding bounding boxes and are colored the same.\n\n* Web Browsing Guidelines *\n1) Don't interact with useless web elements like Login, Sign-in, donation that appear in Webpages\n2) Select strategically to minimize time wasted.\n\nYour reply should strictly follow the format:\n\nThought: {{Your brief thoughts (briefly summarize the info that will help ANSWER)}}\nAction: {{One Action format you choose}}\nThen the User will provide:\nObservation: {{A labeled screenshot Given by User}}\n"),
#       ],
#     ),
#     MessagesPlaceholder(
#       optional=True,
#       variable_name="scratchpad",
#     ),
#     HumanMessagePromptTemplate(
#       prompt=[
#         ImagePromptTemplate(
#           template={"url":"data:image/png;base64,{img}"},
#           input_variables=[
#             "img",
#           ],
#         ),
#         PromptTemplate.from_template("{bbox_descriptions}"),
#         PromptTemplate.from_template("{input}"),
#         # PromptTemplate.from_template("{scratchpad}"),
#       ],
#     ),
#   ],
#   input_variables=[
#     "bbox_descriptions",
#     "img",
#     "input",
#     # "scratchpad",
#   ],
#   partial_variables={"scratchpad":[]},
# )


def log_formatting_descriptions(x):
    try:
        logger.info(f"Formatting descriptions: {x}")
    except Exception as e:
        logger.error(f"Error logging formatting descriptions: {str(e)}")
    return x

def log_prompt(x):
    try:
        logger.info(f"Prompt: {x}")
    except Exception as e:
        logger.error(f"Error logging prompt: {str(e)}")
    return x

def log_llm_response(x):
    try:
        logger.info(f"LLM response: {x}")
    except Exception as e:
        logger.error(f"Error logging LLM response: {str(e)}")
    return x

def log_parsing(x):
    try:
        logger.info(f"Parsing: {x}")
    except Exception as e:
        logger.error(f"Error logging parsing: {str(e)}")
    return x

prompt = ChatPromptTemplate.from_messages([
    # ("system", "Imagine you are a robot browsing the web, just like humans. Now you need to complete a task. In each iteration, you will receive an Observation that includes a screenshot of a webpage and some texts. This screenshot will feature Numerical Labels placed in the TOP LEFT corner of each Web Element. Carefully analyze the visual information to identify the Numerical Label corresponding to the Web Element that requires interaction, then follow the guidelines and choose one of the following actions:\n\n1. Click a Web Element.\n2. Delete existing content in a textbox and then type content.\n3. Scroll up or down.\n4. Wait \n5. Go back\n7. Return to google to start over.\n8. Respond with the final answer\n\nCorrespondingly, Action should STRICTLY follow the format:\n\n- Click [Numerical_Label] \n- Type [Numerical_Label]; [Content] \n- Scroll [Numerical_Label or WINDOW]; [up or down] \n- Wait \n- GoBack\n- Google\n- ANSWER; [content]\n\nKey Guidelines You MUST follow:\n\n* Action guidelines *\n1) Execute only one action per iteration.\n2) When clicking, always use the Numerical Label.\n3) For typing, specify both the Numerical Label and the content.\n4) Use precise Numerical Labels for scrolling.\n5) Utilize 'Wait' when page loading is anticipated.\n6) Apply 'GoBack' to return to the previous page.\n7) Use 'Google' to start a new search from Google's homepage.\n8) Provide the final answer with 'ANSWER' when the task is complete.\n\n* Task completion guidelines *\n1) Accomplish the task efficiently.\n2) Avoid unnecessary actions.\n3) Provide clear, concise final answers.\n\n* Error handling *\n1) If an action fails, try an alternative approach.\n2) If stuck, use 'Google' to start over.\n\nRemember, your goal is to complete the given task effectively and efficiently."),
    ("system", "Imagine you are a robot browsing the web, just like humans. Now you need to complete a task. In each iteration, you will receive an Observation that includes a screenshot of a webpage and some texts. This screenshot will\nfeature Numerical Labels placed in the TOP LEFT corner of each Web Element. Carefully analyze the visual\ninformation to identify the Numerical Label corresponding to the Web Element that requires interaction, then follow\nthe guidelines and choose one of the following actions:\n\n1. Click a Web Element.\n2. Delete existing content in a textbox and then type content.\n3. Scroll up or down.\n4. Wait \n5. Go back\n7. Return to google to start over.\n8. Respond with the final answer\n\nCorrespondingly, Action should STRICTLY follow the format:\n\n- Click [Numerical_Label] \n- Type [Numerical_Label]; [Content] \n- Scroll [Numerical_Label or WINDOW]; [up or down] \n- Wait \n- GoBack\n- Google\n- ANSWER; [content]\n\nKey Guidelines You MUST follow:\n\n* Action guidelines *\n1) Execute only one action per iteration.\n2) When clicking or typing, ensure to select the correct bounding box.\n3) Numeric labels lie in the top-left corner of their corresponding bounding boxes and are colored the same.\n\n* Web Browsing Guidelines *\n1) Don't interact with useless web elements like Login, Sign-in, donation that appear in Webpages\n2) Select strategically to minimize time wasted.\n\nYour reply should strictly follow the format:\n\nThought: {{Your brief thoughts (briefly summarize the info that will help ANSWER)}}\nAction: {{One Action format you choose}}\nThen the User will provide:\nObservation: {{A labeled screenshot Given by User}}\n"),
    ("human", "{input}\n\n{img}\n\n{bbox_descriptions}\n\n{scratchpad}")
])

llm = ChatGoogleGenerativeAI(model="gemini-1.5-pro-latest", max_tokens=4096)


agent = (
    annotate
| RunnablePassthrough.assign(
    prediction=format_descriptions
    | RunnableLambda(log_formatting_descriptions)  # Log after formatting descriptions
    | prompt
    | RunnableLambda(log_prompt)  # Log after prompt
    | llm
    | RunnableLambda(log_llm_response)  # Log after LLM response
    | StrOutputParser()
    | RunnableLambda(log_parsing)  # Log after parsing
    | parse
    )
)

def update_scratchpad(state: AgentState):
    logger.info(f"Updating scratchpad: {state}")
    try:
        old = state.get("scratchpad", "")
        if old:
            if isinstance(old, list):
                # Handle the case where old is a list (previous implementation)
                txt = old[0].content if hasattr(old[0], 'content') else str(old[0])
            else:
                # Handle the case where old is a string
                txt = old
            
            # Find the last step number
            last_line = txt.rsplit("\n", 1)[-1]
            match = re.search(r'\d+', last_line)
            if match:
                step = int(match.group()) + 1
            else:
                step = 1
        else:
            txt = "Previous action observations:"
            step = 1
        
        new_txt = f"{txt}\n{step}. {state['observation']}"
        return {**state, "scratchpad": new_txt}
    except Exception as e:
        logger.error(f"Error in update_scratchpad: {str(e)}")
        # Instead of raising an error, return the state with an error message in the scratchpad
        # error_txt = f"Error updating scratchpad: {str(e)}"
        # return {**state, "scratchpad": error_txt}
        raise RuntimeError(f"Error in update_scratchpad: {str(e)}")
    
# def scratchpad_system_message(text: str):
#     logger.info(f"Scratchpad system message: {text}")
#     try:
#         # return [SystemMessage(content=text)] #open ai
#         return [("system", text)] #google
#     except Exception as e:
#         logger.error(f"Error in scratchpad_system_message: {str(e)}")
#         raise RuntimeError(f"Error in scratchpad_system_message: {str(e)}")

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
            logger.info(f"Page: {self}")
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
# from typing import List, Optional, Dict, Any
# from typing_extensions import TypedDict
# import re
# import time

# # LangChain and related imports
# from langchain_core.messages import BaseMessage, SystemMessage
# from langchain import hub
# from langchain_core.output_parsers import StrOutputParser
# from langchain_core.runnables import RunnablePassthrough, chain as chain_decorator
# # from langchain_openai import ChatOpenAI
# from langchain_google_genai import ChatGoogleGenerativeAI

# from langgraph.graph import END, START, StateGraph
# from langchain_core.runnables import RunnableLambda

# # Playwright import
# from playwright.async_api import Page, async_playwright

# # IPython import (if needed)
# from IPython import display

# from difflib import SequenceMatcher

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
#     page: Page  # The Playwright web page lets us interact with the web environment
#     input: str  # User request
#     img: str  # b64 encoded screenshot
#     bboxes: List[BBox]  # The bounding boxes from the browser annotation function
#     prediction: Prediction  # The Agent's output
#     # A system message (or messages) containing the intermediate steps
#     scratchpad: List[BaseMessage]
#     observation: str  # The most recent response from a tool
#     # task_objective: str  # New field for storing the original task
#     # # subtasks: List[Dict[str, str]]  # New field for storing subtasks
#     # # current_subtask: int  # New field for tracking current subtask
#     # action_history: List[Dict[str, Any]]  # New field for tracking action history
#     # start_time: float  # New field for tracking task duration
#     # refocus_attempts: int  # New field for tracking refocus attempts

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
#         logger.debug(f"action_block: {action_block}")
#         action_str = action_block[len(action_prefix) :]
#         logger.debug(f"action_str: {action_str}")
#         split_output = action_str.split(" ", 1)
#         logger.debug(f"split_output: {split_output}")
#         if len(split_output) == 1:
#             action, action_input = split_output[0], None
#         else:
#             action, action_input = split_output
#         action = action.strip()
#         if action_input is not None:
#             action_input = [
#                 inp.strip().strip("[]") for inp in action_input.strip().split(";")
#             ]
#         # logger.debug(f"action: {action}")
#         # logger.debug(f"action_input: {action_input}")
#         # if action == "Refocus":
#         #     return {"action": "Refocus", "args": None}
#         return {"action": action, "args": action_input}
#     except Exception as e:
#         logger.error(f"Error in parse: {str(e)}")
#         raise RuntimeError(f"Error in parse: {str(e)}")

# # def calculate_similarity(text1: str, text2: str) -> float:
# #     logger.info(f"Calculating similarity: {text1} and {text2}")
# #     try:
# #         vectorizer = TfidfVectorizer()
# #         tfidf_matrix = vectorizer.fit_transform([text1, text2])
# #         return cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
# #     except Exception as e:
# #         logger.error(f"Error in calculate_similarity: {str(e)}")
# #         raise RuntimeError(f"Error in calculate_similarity: {str(e)}")
    
# # def is_task_relevant(state: AgentState) -> bool:
# #     logger.info(f"Checking if task is relevant: {state}")
# #     try:
# #         page_content = state.get("observation", "")
# #         similarity = calculate_similarity(state["task_objective"], page_content)
# #         return similarity > 0.3  # Adjust this threshold as needed
# #     except Exception as e:
# #         logger.error(f"Error in is_task_relevant: {str(e)}")
# #         raise RuntimeError(f"Error in is_task_relevant: {str(e)}")
    
# prompt = hub.pull("wfh/web-voyager")

# # task_focus_instructions = """
# # Always keep the main task objective in mind. If you find yourself deviating from the task,
# # use the Refocus action to get back on track. Break complex tasks into subtasks and focus on
# # completing one subtask at a time.
# # """
# # prompt = prompt + task_focus_instructions

# # async def refocus(state: AgentState) -> AgentState:
# #     logger.info(f"Refocusing on the original task: {state}")
# #     try:
# #         # current_subtask = state["subtasks"][state["current_subtask"]]
# #         # refocus_prompt = f"The current task is: {state['task_objective']}. We are working on the subtask: {current_subtask['description']}. Suggest a relevant search query to refocus on this task."
# #         refocus_prompt = f"The current task is: {state['task_objective']}. Suggest a relevant search query to refocus on this task."
# #         refocus_query = llm.predict(refocus_prompt)
# #         page = state["page"]
# #         await page.goto("https://www.google.com")
# #         await page.fill('input[name="q"]', refocus_query)
# #         await page.press('input[name="q"]', 'Enter')
# #         state["observation"] = f"Refocused on the task. Searched for: {refocus_query}"
# #         state["current_subtask"] = 0
# #         if state["refocus_attempts"] is None:
# #             state["refocus_attempts"] = 0
# #         state["refocus_attempts"] += 1
# #         return state
        
# #     except Exception as e:
# #         logger.error(f"Error in refocus: {str(e)}")
# #         raise RuntimeError(f"Error in refocus: {str(e)}")  

# llm = ChatGoogleGenerativeAI(model="gemini-1.5-pro-latest", max_tokens=4096)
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
#     def __init__(self, *args,**kwargs):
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



#     async def call_agent(self, initial_state: Dict[str, Any], max_steps: int = 50):
#         logger.info(f"Calling agent with question: {initial_state}")
#         try:
#             event_stream = graph.astream(
#                 {
#                     "page": self.page,
#                     "input": initial_state["input"],
#                     "scratchpad": initial_state["scratchpad"],
#                     # "task_objective": initial_state["task_objective"],
#                     # # "subtasks": initial_state["subtasks"],
#                     # # "current_subtask": initial_state["current_subtask"],
#                     # "action_history": initial_state["action_history"],
#                     # "start_time": initial_state["start_time"],
#                     # "refocus_attempts": initial_state["refocus_attempts"],
#                     # "observation": initial_state["observation"],
#                 },
#                 {
#                     "recursion_limit": max_steps,
#                 },
#             )
#             final_answer = None
#             steps = []
#             async for event in event_stream:
#                 if "agent" not in event:
#                     logger.warn(f"Unexpected message type: {type(event)} at position {event}")
#                     continue # Skip unexpected messages

#                 state = event["agent"] or {}
#                 pred = state.get("prediction") or {}
#                 action = pred.get("action")
#                 action_input = pred.get("args")

#                 logger.debug(f"State: {state}")
#                 logger.debug(f"pred: {pred}")
#                 logger.debug(f"action: {action}")
#                 logger.debug(f"action_input: {action_input}")

#                 # try:
#                 #     if len(state["observation"]) > 0 and not is_task_relevant(state):
#                 #         logger.warn("Task deviation detected. Refocusing.")
#                 #         if state["refocus_attempts"] < 3:  # Limit refocus attempts
#                 #             state = await refocus(state)
#                 #             continue
#                 #         else:
#                 #             logger.warn("Max refocus attempts reached. Continuing with current path.")
#                 # except Exception as e:
#                 #     logger.error(f"Error in task relevance check: {str(e)}")
#                 #     continue
#                 # Update action history
#                 # state["action_history"].append(pred)
                
#                 logger.debug(f"State: type: {type(state)}")

#                 logger.debug(f"State: {state}")
#                 # # Check for task completion or timeout
#                 # elapsed_time = time.time() - state["start_time"]
#                 # if elapsed_time > 300:  # 5 minutes timeout
#                 #     final_answer = action_input[0] if action_input else "Task timed out"
#                 #     break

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
#         logger.info(f"Executing with question: {kwargs}")
#         try:
#             await self.initialize()
#             if not self.page or self.page.is_closed():
#                 raise RuntimeError("Page is not initialized or has been closed")
#             task_objective = kwargs['description']
#             # subtasks = break_into_subtasks(task_objective)
#             initial_state = {
#                 "page": self.page,
#                 "input": task_objective,
#                 "scratchpad": [],
#                 # "task_objective": task_objective,
#                 # # "subtasks": subtasks,
#                 # # "current_subtask": 0,
#                 # "action_history": [],
#                 # "start_time": time.time(),
#                 # "refocus_attempts": 0,
#                 # "observation": ""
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
