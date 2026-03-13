import os
from getpass import getpass
import asyncio
import platform
import base64
from typing import List, Optional, Any, Dict
from typing_extensions import TypedDict
import re
import time
import json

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
from playwright.async_api import Page, async_playwright, TimeoutError as PlaywrightTimeoutError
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

from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from sentence_transformers import SentenceTransformer
import torch
from urllib.parse import urlparse
from functools import lru_cache

model = SentenceTransformer('all-MiniLM-L6-v2')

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
    # task_objective: str  # The task objective
    subtasks: List[Dict[str, str]]  # The subtasks
    current_subtask: int  # The current subtask
    action_history: List[Dict[str, Any]]  # The action history
    start_time: float  # The start time of the task
    refocus_attempts: int  # The number of refocus attempts

import io
from PIL import Image

async def capture_screenshot(page):
    screenshot = await page.screenshot(type='jpeg', quality=80)
    img = Image.open(io.BytesIO(screenshot))
    img.thumbnail((800, 600))  # Resize image to reduce size
    buffered = io.BytesIO()
    img.save(buffered, format="JPEG")
    return base64.b64encode(buffered.getvalue()).decode()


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
        # type_args = state["prediction"]["args"]
        type_args = state["prediction"].get("args", [])
        if type_args is None or len(type_args) != 2:
            return (
                f"Failed to type in element from bounding box labeled as number {type_args}"
            )
        bbox_id = type_args[0]
        bbox_id = int(bbox_id)
        # bbox = state["bboxes"][bbox_id]
        bboxes = state.get("bboxes", [])
        bbox = bboxes[bbox_id]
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

async def refocus(state: AgentState):
    logger.info(f"Refocusing on the original task: {state}")
    try:
        current_subtask = state["subtasks"][state["current_subtask"]]
        refocus_prompt = f"The current task objective is: {state['input']}\nWe are currently working on {current_subtask}.\nAction history: {state['action_history']}\nSuggest a relevant task among the subtasks: {state['subtasks']}"
        
        try:
            refocus_query = await llm.ainvoke(refocus_prompt)
            logger.debug(f"Refocus query: {refocus_query}")
        except Exception as e:
            logger.error(f"Error generating refocus query: {str(e)}")
            refocus_query = f"continue {state['input']}"

        page = state["page"]
        try:
            await to_google(state)
            logger.debug(f"Navigated to Google.")
        except Exception as e:
            logger.error(f"Error navigating to Google: {str(e)}")
            state["observation"] = "Failed to navigate to Google for refocusing."
            return state

        # try:
        #     await page.wait_for_selector('input[name="q"]', timeout=60000)
        #     logger.debug(f"Found search input.")
        #     await page.fill('input[name="q"]', refocus_query)
        #     logger.debug(f"Filled search input with: {refocus_query}")
        #     await page.keyboard.press('Enter')
        #     logger.debug(f"Pressed Enter after filling search input.")
        # except Exception as e:
        #     logger.error(f"Error performing Google search: {str(e)}")
        #     state["observation"] = f"Failed to search Google for: {refocus_query}"
        #     return state

        state["observation"] = f"Refocused on the task. Searched for: {refocus_query}"
        state["current_subtask"] = 0
        if state["refocus_attempts"] is None:
            state["refocus_attempts"] = 0
        state["refocus_attempts"] += 1
        logger.debug(f"Refocus attempts: {state['refocus_attempts']}")
        return state
        
    except Exception as e:
        logger.error(f"Unexpected error in refocus: {str(e)}")
        state["observation"] = f"Failed to refocus due to an unexpected error: {str(e)}"
        return state
        
def answer(state: AgentState):
    logger.info(f"Answering: {state}")
    try:
        prediction = state.get("prediction", {})
        args = prediction.get("args", [])
        if args and isinstance(args, list) and len(args) > 0:
            return args[0]
        else:
            logger.warning("No valid answer found in prediction args")
            return "No answer available"
    except Exception as e:
        logger.error(f"Error in answer function: {str(e)}")
        return "Error occurred while retrieving the answer"

def calculate_semantic_similarity(text1: str, text2: str) -> float:
    logger.info(f"Calculating semantic similarity: {text1} and {text2}")
    try:
        embeddings = model.encode([text1, text2])
        similarity = torch.cosine_similarity(torch.tensor(embeddings[0]), torch.tensor(embeddings[1]), dim=0).item()
        logger.debug(f"Calculated similarity: {similarity}")
        return similarity
    except Exception as e:
        logger.error(f"Error in calculate_semantic_similarity: {str(e)}")
        return 0.0  # Return lowest similarity on error

def is_relevant_domain(url: str, input_objective: str) -> bool:
    logger.info(f"Checking if domain is relevant: {url} for {input_objective}")
    try:
        domain = urlparse(url).netloc
        logger.debug(f"Extracted domain: {domain}")
        is_relevant = calculate_semantic_similarity(domain, input_objective) > 0.3
        logger.debug(f"Domain relevance: {is_relevant}")
        return is_relevant
    except Exception as e:
        logger.error(f"Error in is_relevant_domain: {str(e)}")
        return False  # Assume not relevant on error

async def is_task_relevant(state: AgentState) -> bool:
    logger.info(f"Checking if task is relevant: {state}")
    try:
        page = state["page"]
        input_objective = state["input"]
        
        # Check URL relevance
        try:
            current_url = await page.url
            logger.debug(f"Current URL: {current_url}")
            if not is_relevant_domain(current_url, input_objective):
                logger.debug("URL is not relevant to the task objective.")
                return False
        except Exception as e:
            logger.error(f"Error checking URL relevance: {str(e)}")
            # Continue execution even if URL check fails
        
        # Check page title relevance
        try:
            page_title = await page.title()
            logger.debug(f"Page title: {page_title}")
            title_similarity = calculate_semantic_similarity(page_title, input_objective)
            logger.debug(f"Title similarity: {title_similarity}")
        except Exception as e:
            logger.error(f"Error checking title relevance: {str(e)}")
            title_similarity = 0.0
        
        # Check visible text content
        try:
            visible_text = await page.evaluate('() => document.body.innerText')
            logger.debug(f"Visible text content length: {len(visible_text)}")
            content_similarity = calculate_semantic_similarity(visible_text, input_objective)
            logger.debug(f"Content similarity: {content_similarity}")
        except Exception as e:
            logger.error(f"Error checking content relevance: {str(e)}")
            content_similarity = 0.0
        
        # Check for relevant elements (e.g., video players for video tasks)
        try:
            has_video = await page.evaluate('() => document.querySelector("video") !== null')
            logger.debug(f"Has video player: {has_video}")
        except Exception as e:
            logger.error(f"Error checking for video elements: {str(e)}")
            has_video = False
        
        # Combine factors
        relevance_score = (
            title_similarity * 0.3 +
            content_similarity * 0.5 +
            (0.2 if has_video and "video" in input_objective.lower() else 0)
        )
        logger.debug(f"Combined relevance score: {relevance_score}")
        
        if relevance_score > 0.6:
            logger.debug("Task is relevant.")
            return True
        elif relevance_score < 0.3:
            logger.debug("Task is not relevant.")
            return False
        else:
            # Consult LLM for borderline cases
            try:
                prompt = f"""
                Task Objective: {input_objective}
                Current URL: {current_url}
                Page Title: {page_title}
                Content Similarity: {content_similarity}
                Has Video Player: {has_video}

                Based on this information, is the current webpage relevant to achieving the task objective?
                Answer with 'Yes' or 'No' and provide a brief explanation.
                """
                logger.debug("Consulting LLM for relevance.")
                response = await cached_llm_predict(prompt)
                is_relevant = response.lower().startswith('yes')
                logger.debug(f"LLM response: {response}, is relevant: {is_relevant}")
                return is_relevant
            except Exception as e:
                logger.error(f"Error consulting LLM for relevance: {str(e)}")
                return False  # Assume not relevant if LLM consultation fails
    
    except Exception as e:
        logger.error(f"Unexpected error in is_task_relevant: {str(e)}")
        return False  # Assume not relevant if we encounter an unexpected error


with open(f"./tools/mark_page.js") as f:
    logger.info(f"Marking page: {f}")
    try:
        mark_page_script = f.read()
    except Exception as e:
        logger.error(f"Error in mark_page: {str(e)}")
        raise RuntimeError(f"Error in mark_page: {str(e)}")

# @retry(
#     stop=stop_after_attempt(3),
#     wait=wait_exponential(multiplier=1, min=2, max=10),
#     retry=retry_if_exception_type((Exception,)),
#     reraise=True
# )
@chain_decorator
async def mark_page(page):
    logger.info(f"Marking page: {page}")
    try:
        # Check if the page is still valid
        if page.is_closed():
            logger.error("The page is already closed.")
            return {"img": None, "bboxes": []}

        await page.evaluate(mark_page_script)
        
        bboxes = None
        for _ in range(10):
            try:
                bboxes = await page.evaluate("markPage()")
                if bboxes:
                    break
            except Exception as e:
                logger.warning(f"Error while marking page, retrying: {str(e)}")
                await asyncio.sleep(3)
        
        if not bboxes:
            raise Exception("Failed to mark page after multiple attempts")

        screenshot = await capture_screenshot(page)
        
        # Ensure the bboxes don't follow us around
        await page.evaluate("unmarkPage()")
        
        return {
            "img": screenshot,
            "bboxes": bboxes,
        }
    except Exception as e:
        logger.error(f"Error in mark_page: {str(e)}")
        raise RuntimeError(f"Error in mark_page: {str(e)}")
    
# @retry(
#     stop=stop_after_attempt(3),
#     wait=wait_exponential(multiplier=1, min=2, max=10),
#     retry=retry_if_exception_type((Exception,)),
#     reraise=True
# )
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
        task_info = f"\nCurrent Input Objective: {state['input']}\n"
        task_info += f"Current Subtask: {state['subtasks'][state['current_subtask']]['description']}\n"
        # scratchpad = state.get("scratchpad", [])
        # if isinstance(scratchpad, list) and len(scratchpad) > 0 and isinstance(scratchpad[0], tuple):
        #     scratchpad = scratchpad[0][1]  # Extract the content from the tuple
        return {
            **state,
            "bbox_descriptions": bbox_descriptions,
            "task_info": task_info,
            "scratchpad": state.get("scratchpad", "")
        }
    except Exception as e:
        logger.error(f"Error in format_descriptions: {str(e)}")
        return {
            **state,
            "bbox_descriptions": "Error formatting descriptions",
            "task_info": "Error retrieving task information",
            "scratchpad": state.get("scratchpad", "")
        }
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

# what are the reasons for this error. do you see any solution in the file to stop it. if so what. and why is not able to stop it. and suggest solution to  not face this error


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
    # ("system", "Imagine you are a robot browsing the web, just like humans. Now you need to complete a task. In each iteration, you will receive an Observation that includes a screenshot of a webpage and some texts. This screenshot will\nfeature Numerical Labels placed in the TOP LEFT corner of each Web Element. Carefully analyze the visual\ninformation to identify the Numerical Label corresponding to the Web Element that requires interaction, then follow\nthe guidelines and choose one of the following actions:\n\n1. Click a Web Element.\n2. Delete existing content in a textbox and then type content.\n3. Scroll up or down.\n4. Wait \n5. Go back\n6. Return to google to start over.\n7. Respond with the final answer\n8. Refocus action on task objective\n\nCorrespondingly, Action should STRICTLY follow the format:\n\n- Click [Numerical_Label] \n- Type [Numerical_Label]; [Content] \n- Scroll [Numerical_Label or WINDOW]; [up or down] \n- Wait \n- GoBack\n- Google\n- ANSWER; [content] \n- Refocus\n\nKey Guidelines You MUST follow:\n\n* Action guidelines *\n1) Execute only one action per iteration.\n2) When clicking or typing, ensure to select the correct bounding box.\n3) Numeric labels lie in the top-left corner of their corresponding bounding boxes and are colored the same.\n\n* Web Browsing Guidelines *\n1) Don't interact with useless web elements like Login, Sign-in, donation that appear in Webpages\n2) Select strategically to minimize time wasted.\n\nYour reply should strictly follow the format:\n\nThought: {{Your brief thoughts (briefly summarize the info that will help ANSWER)}}\nAction: {{One Action format you choose}}\nThen the User will provide:\nObservation: {{A labeled screenshot Given by User}}\n"),
    ("system", """Imagine you are a robot browsing the web, just like humans. Now you need to complete a task. In each iteration, you will receive an Observation that includes a screenshot of a webpage and some texts. This screenshot will
                    feature Numerical Labels placed in the TOP LEFT corner of each Web Element. Carefully analyze the visual
                    information to identify the Numerical Label corresponding to the Web Element that requires interaction, then follow
                    the guidelines and choose one of the following actions:

                    1. Click a Web Element.
                    2. Delete existing content in a textbox and then type content.
                    3. Scroll up or down.
                    4. Wait 
                    5. Go back
                    6. Return to google to start over.
                    7. Respond with the final answer if confidence > 0.9
                    8. Refocus action on task objective

                    Correspondingly, Action should STRICTLY follow the format:

                    - Click [Numerical_Label] 
                    - Type [Numerical_Label]; [Content] 
                    - Scroll [Numerical_Label or WINDOW]; [up or down] 
                    - Wait 
                    - GoBack
                    - Google
                    - ANSWER; [content] 
                    - Refocus

                    Key Guidelines You MUST follow:

                    * Action guidelines *
                    1) Execute only one action per iteration.
                    2) When clicking or typing, ensure to select the correct bounding box.
                    3) Numeric labels lie in the top-left corner of their corresponding bounding boxes and are colored the same.

                    * Web Browsing Guidelines *
                    1) Don't interact with useless web elements like Login, Sign-in, donation that appear in Webpages
                    2) Skip ads, popups and other non-relevant content.
                    3) Incase you see captchas, try solving them mimicking a real mouse movements like humans(dragging mouse pointer in non-linear way)
                    3) Always check if you are on the correct webURL before interacting with the web elements.
                    4) If you are on the correct webURL, then interact with the web elements.
                    5) If you are not on the correct webURL, then navigate back to the correct webURL.
                    6) Select strategically to minimize time wasted.

                    * Task Completion Guidelines *
                    1) Constantly evaluate if the current state matches the task objective.
                    2) If the task objective has been achieved, respond with ANSWER only after confidence > 0.9.
                    3) Do not perform unnecessary actions after the task is complete.
                    4) If you're on the correct webURL and see current content matches the task objective, use ANSWER to indicate completion.

                    Your reply should strictly follow the format:

                    Thought: {{Your brief thoughts (briefly summarize the info that will help ANSWER)}}
                    Action: {{One Action format you choose}}

                    Then the User will provide:
                    Observation: {{A labeled screenshot Given by User}}
                    """),
    ("human", "{task_info}\n\n{input}\n\n{img}\n\n{bbox_descriptions}\n\n{scratchpad}")
])

llm = ChatGoogleGenerativeAI(model="gemini-1.5-pro-latest", max_tokens=4096)

@lru_cache(maxsize=100)
async def cached_llm_predict(prompt: str):
    return await llm.apredict(prompt)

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
    "ANSWER": answer,
    "Refocus": refocus,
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

async def create_subtasks(input_objective):
    logger.info(f"Creating subtasks for objective: {input_objective}")
    try:
        # subtask_prompt = f"""
        # Analyze the following task objective in the context of web browsing and break it down appropriately:

        # Task Objective: {task_objective}
        # Available tools for browser: {list(tools.keys())}

        # Instructions:
        # 1. If the task is a simple, atomic action (like clicking a specific button or typing a short query), 
        #    return it as a single subtask.
        # 2. For complex tasks, break them down into 2-5 logical subtasks.
        # 3. Consider the context of web browsing and the available tools.
        # 4. Ensure each subtask is concrete and actionable.
        # 5. Maintain the overall context and goal of the main task in each subtask.

        # Please list the subtask(s) in the following format:
        # 1. [Subtask 1 description]
        # 2. [Subtask 2 description]
        # ...

        # Remember: The number of subtasks should reflect the complexity of the main task. 
        # Simple tasks might have only one subtask, while complex ones could have up to five.
        # """

        subtask_prompt = f"""
        Analyze the following task objective in the context of web browsing and break it down into appropriate subtasks:

        Task Objective: {input_objective}
        Available tools for browser: {list(tools.keys())}

        Instructions:
        1. For simple, direct actions (e.g., navigating to a specific URL, clicking a button, or typing a short query):
        - Create a single, precise subtask.
        - Example: "Navigate directly to https://www.youtube.com"

        2. For more complex tasks:
        - Break down into 2-5 logical, sequential subtasks.
        - Each subtask should be a concrete, actionable step.

        3. Consider the current context:
        - If already on the correct website, focus on subsequent actions.
        - If navigation is needed, make it the first subtask.

        4. Utilize available tools effectively:
        - Prefer direct actions (e.g., 'Type' for URL entry) over indirect ones (e.g., searching).
        - Use 'Click' for interacting with page elements.
        - Use 'Wait' only when necessary for page loading.

        5. Maintain task continuity:
        - Ensure each subtask logically leads to the next.
        - The final subtask should align with the overall objective.

        Please list the subtask(s) in the following format:
        1. [Specific, actionable subtask description]
        2. [Next logical step]
        ...

        Remember: 
        - Adapt the number and complexity of subtasks to the main objective.
        - Simple tasks might have only one subtask, while complex ones could have up to five.
        - Be as specific and direct as possible in each subtask description.
        """

        # Use the LLM to generate subtasks
        subtasks_response = await cached_llm_predict(subtask_prompt)

        # Parse the LLM response into a list of subtasks
        subtasks = []
        for line in subtasks_response.split('\n'):
            if line.strip() and line[0].isdigit():
                subtask = line.split('.', 1)[1].strip()
                subtasks.append({"description": subtask, "completed": False})

        if not subtasks:
            logger.warning("No subtasks were generated. Using the main task as a single subtask.")
            subtasks = [{"description": input_objective, "completed": False}]

        logger.info(f"Created subtasks: {subtasks}")
        return subtasks

    except Exception as e:
        logger.error(f"Error in create_subtasks: {str(e)}")
        # If there's an error, return the main task as a single subtask
        return [{"description": input_objective, "completed": False}]
    
async def check_task_relevance(state):
    logger.info(f"Checking task relevance: {state}")
    try:
        if state.get("steps_since_last_relevance_check", 0) >= 3:  # Check every 5 steps
            try:
                if len(state["observation"] or []) > 0 and not await is_task_relevant(state):
                    logger.warning("Task deviation detected. Refocusing.")
                    if state["refocus_attempts"] < 3:
                        state = await refocus(state)
                    else:
                        logger.warning("Max refocus attempts reached. Continuing with current path.")
            except Exception as e:
                logger.error(f"Error in task relevance check: {str(e)}")
            finally:
                state["steps_since_last_relevance_check"] = 0
        else:
            state["steps_since_last_relevance_check"] = state.get("steps_since_last_relevance_check", 0) + 1
        return state
    except Exception as e:
        logger.error(f"Error in check_task_relevance: {str(e)}")
        raise RuntimeError(f"Error in check_task_relevance: {str(e)}")

class WebBrowser:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.state_history = []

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
        try:
            if hasattr(self, 'page') and self.page:
                await self.page.close()
            if hasattr(self, 'context') and self.context:
                await self.context.close()
            if hasattr(self, 'browser') and self.browser:
                await self.browser.close()
            if hasattr(self, 'playwright') and self.playwright:
                await self.playwright.stop()
        except Exception as cleanup_error:
            logger.warning(f"Error during browser cleanup: {cleanup_error}")

    async def __aenter__(self):
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()
        return False

    async def call_agent(self, initial_state: dict, max_steps: int = 50):
        logger.info(f"Calling agent with initial_state: {initial_state}")
        try:
            event_stream = graph.astream(
                {
                    "page": self.page,
                    # "task_objective": initial_state["task_objective"],
                    "input": initial_state["input"],
                    "scratchpad": initial_state["scratchpad"],
                    "subtasks": initial_state["subtasks"],
                    "current_subtask": initial_state["current_subtask"],
                    "action_history": initial_state["action_history"],
                    "start_time": initial_state["start_time"],
                    "refocus_attempts": initial_state["refocus_attempts"],
                },
                {
                    "recursion_limit": max_steps,
                },
            )
            final_answer = None
            steps = []
            async for event in event_stream:
                if "agent" not in event:
                    logger.warning(f"Unexpected message type: {type(event)} at position {event}")
                    continue # Skip unexpected messages
                state = event["agent"] or {}
                pred = state.get("prediction") or {}
                action = pred.get("action")
                action_input = pred.get("args")

                logger.debug(f"State: {state}")
                logger.debug(f"Pred: {pred}")
                logger.debug(f"Action: {action}")
                logger.debug(f"Action Input: {action_input}")

                try:
                    # if len(state["observation"] or []) > 0 and not is_task_relevant(state):
                    #     logger.warning("Task deviation detected. Refocusing.")
                    #     if state["refocus_attempts"] < 3:  # Limit refocus attempts
                    #         state = await refocus(state)
                    #         continue
                    #     else:
                    #         logger.warning("Max refocus attempts reached. Continuing with current path.")
                    state = await check_task_relevance(state)
                except Exception as e:
                    logger.error(f"Error in task relevance check: {str(e)}")
                    continue
                # Update action history
                state["action_history"].append(pred)
                
                logger.debug(f"State: type: {type(state)}")
                # Check for subtask completion
                try:
                    if action == "ANSWER":
                        state["subtasks"][state["current_subtask"]]["status"] = "completed"
                        state["current_subtask"] += 1
                        state["input"] = state["subtasks"][state["current_subtask"]]["description"]
                        if state["current_subtask"] >= len(state["subtasks"]):
                            final_answer = action_input[0]
                            break
                        else:
                            logger.info(f"Moving to next subtask: {state['subtasks'][state['current_subtask']]['description']}")
                            continue  
                except Exception as e:
                    logger.error(f"Error in subtask completion: {str(e)}")
                    continue

                logger.debug(f"State: {state}")

                logger.debug(f"State subtasks: {state['subtasks']}")
                # Check for task completion or timeout
                elapsed_time = time.time() - state["start_time"]
                if elapsed_time > 300:  # 5 minutes timeout
                    final_answer = action_input[0] if action_input else "Task timed out"
                    break

                logger.debug(f"elapsed_time: {elapsed_time}")

                # Update subtasks
                subtasks = state.get("subtasks", [])
                logger.debug(f"Subtasks: {subtasks}")
                logger.debug(f"Current subtask: {state['current_subtask']}")
                subtasks[state["current_subtask"]]["status"] = "in_progress"
                logger.debug(f"Subtasks: {subtasks}")
                state["subtasks"] = subtasks

                logger.debug(f"State subtasks: {state['subtasks']}")
                logger.debug(f"State current_subtask: {state['current_subtask']}")

                self.state_history.append(state)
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
            input_objective = kwargs['description']+ "\n\n parameters: "+json.dumps(kwargs['parameters'])
            subtasks = await create_subtasks(input_objective)
            initial_state = {
                "page": self.page,
                # "task_objective": subtasks[0]["description"],
                "input": input_objective,
                "scratchpad": [],
                "observation": "",
                "subtasks": subtasks,
                "current_subtask": 0,
                "action_history": [],
                "start_time": time.time(),
                "refocus_attempts": 0,
            }

            max_retries = 3
            retry_count = 0
            
            while retry_count < max_retries:
                try:
                    response = await self.call_agent(initial_state)
                    logger.info(f"Response: {response}")
                    logger.info(f"Page: {self.page}")
                    logger.info(f"Self: {self}")
                    return response
                except PlaywrightTimeoutError as e:
                    logger.error(f"Timeout error occurred: {str(e)}")
                    retry_count += 1
                    if retry_count < max_retries:
                        logger.info(f"Retrying... Attempt {retry_count} of {max_retries}")
                        await asyncio.sleep(2 ** retry_count)  # Exponential backoff
                    else:
                        logger.error("Max retries exceeded. Attempting recovery.")
                        recovery_successful = await self.attempt_recovery(initial_state)
                        if recovery_successful:
                            retry_count = 0
                        else:
                            logger.error("Recovery failed. Aborting execution.")
                            raise RuntimeError("Failed to recover from errors")
                except Exception as e:
                    logger.error(f"Unexpected error occurred: {str(e)}")
                    raise RuntimeError(f"Unexpected error: {str(e)}")
        
            return self.state
        except Exception as e:
            logger.error(f"Error in execute: {str(e)}")
            raise RuntimeError(f"Error in execute: {str(e)}")
        finally:
            try:
                if hasattr(self, 'page') and self.page:
                    await self.page.close()
                if hasattr(self, 'context') and self.context:
                    await self.context.close()
                if hasattr(self, 'browser') and self.browser:
                    await self.browser.close()
                if hasattr(self, 'playwright') and self.playwright:
                    await self.playwright.stop()
            except Exception as cleanup_error:
                logger.warning(f"Error during browser cleanup: {cleanup_error}")

# Usage example
async def main():
    web_browser = WebBrowser()
    # response = await web_browser.execute("watch andrej karpathy make more video part 1 and part 2")
    # logger.info(response)

if __name__ == "__main__":
    asyncio.run(main())

