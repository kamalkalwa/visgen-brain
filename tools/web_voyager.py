import os
from getpass import getpass
import nest_asyncio
import asyncio
import platform
import base64
from typing import List, Optional
from typing_extensions import TypedDict
from langchain_core.messages import BaseMessage, SystemMessage
from playwright.async_api import Page, async_playwright
from langchain import hub
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, chain as chain_decorator
from langchain_openai import ChatOpenAI
import re
from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableLambda
from IPython import display

# Apply nest_asyncio for running async playwright in a Jupyter notebook
nest_asyncio.apply()

class BBox(TypedDict):
    x: float
    y: float
    text: str
    type: str
    ariaLabel: str

class Prediction(TypedDict):
    action: str
    args: Optional[List[str]]

class AgentState(TypedDict):
    page: Page
    input: str
    img: str
    bboxes: List[BBox]
    prediction: Prediction
    scratchpad: List[BaseMessage]
    observation: str

class WebVoyager:
    def __init__(self):
        self._getpass("OPENAI_API_KEY")
        self.load_mark_page_script()
        self.setup_llm_and_agent()
        self.setup_graph()

    @staticmethod
    def _getpass(env_var: str):
        if not os.environ.get(env_var):
            os.environ[env_var] = getpass(f"{env_var}=")

    def load_mark_page_script(self):
        with open("mark_page.js") as f:
            self.mark_page_script = f.read()

    def setup_llm_and_agent(self):
        prompt = hub.pull("wfh/web-voyager")
        self.llm = ChatOpenAI(model="gpt-4-vision-preview", max_tokens=4096)
        self.agent = self.annotate | RunnablePassthrough.assign(
            prediction=self.format_descriptions | prompt | self.llm | StrOutputParser() | self.parse
        )

    def setup_graph(self):
        graph_builder = StateGraph(AgentState)
        graph_builder.add_node("agent", self.agent)
        graph_builder.add_edge(START, "agent")
        graph_builder.add_node("update_scratchpad", self.update_scratchpad)
        graph_builder.add_edge("update_scratchpad", "agent")

        tools = {
            "Click": self.click,
            "Type": self.type_text,
            "Scroll": self.scroll,
            "Wait": self.wait,
            "GoBack": self.go_back,
            "Google": self.to_google,
        }

        for node_name, tool in tools.items():
            graph_builder.add_node(
                node_name,
                RunnableLambda(tool) | (lambda observation: {"observation": observation}),
            )
            graph_builder.add_edge(node_name, "update_scratchpad")

        graph_builder.add_conditional_edges("agent", self.select_tool)
        self.graph = graph_builder.compile()

    @staticmethod
    async def click(state: AgentState):
        page = state["page"]
        click_args = state["prediction"]["args"]
        if click_args is None or len(click_args) != 1:
            return f"Failed to click bounding box labeled as number {click_args}"
        bbox_id = int(click_args[0])
        try:
            bbox = state["bboxes"][bbox_id]
        except Exception:
            return f"Error: no bbox for : {bbox_id}"
        x, y = bbox["x"], bbox["y"]
        await page.mouse.click(x, y)
        return f"Clicked {bbox_id}"

    @staticmethod
    async def type_text(state: AgentState):
        page = state["page"]
        type_args = state["prediction"]["args"]
        if type_args is None or len(type_args) != 2:
            return f"Failed to type in element from bounding box labeled as number {type_args}"
        bbox_id = int(type_args[0])
        bbox = state["bboxes"][bbox_id]
        x, y = bbox["x"], bbox["y"]
        text_content = type_args[1]
        await page.mouse.click(x, y)
        select_all = "Meta+A" if platform.system() == "Darwin" else "Control+A"
        await page.keyboard.press(select_all)
        await page.keyboard.press("Backspace")
        await page.keyboard.type(text_content)
        await page.keyboard.press("Enter")
        return f"Typed {text_content} and submitted"

    @staticmethod
    async def scroll(state: AgentState):
        page = state["page"]
        scroll_args = state["prediction"]["args"]
        if scroll_args is None or len(scroll_args) != 2:
            return "Failed to scroll due to incorrect arguments."

        target, direction = scroll_args

        if target.upper() == "WINDOW":
            scroll_amount = 500
            scroll_direction = -scroll_amount if direction.lower() == "up" else scroll_amount
            await page.evaluate(f"window.scrollBy(0, {scroll_direction})")
        else:
            scroll_amount = 200
            target_id = int(target)
            bbox = state["bboxes"][target_id]
            x, y = bbox["x"], bbox["y"]
            scroll_direction = -scroll_amount if direction.lower() == "up" else scroll_amount
            await page.mouse.move(x, y)
            await page.mouse.wheel(0, scroll_direction)

        return f"Scrolled {direction} in {'window' if target.upper() == 'WINDOW' else 'element'}"

    @staticmethod
    async def wait(state: AgentState):
        sleep_time = 5
        await asyncio.sleep(sleep_time)
        return f"Waited for {sleep_time}s."

    @staticmethod
    async def go_back(state: AgentState):
        page = state["page"]
        await page.go_back()
        return f"Navigated back a page to {page.url}."

    @staticmethod
    async def to_google(state: AgentState):
        page = state["page"]
        await page.goto("https://www.google.com/")
        return "Navigated to google.com."

    @chain_decorator
    async def mark_page(self, page):
        await page.evaluate(self.mark_page_script)
        for _ in range(10):
            try:
                bboxes = await page.evaluate("markPage()")
                break
            except Exception:
                asyncio.sleep(3)
        screenshot = await page.screenshot()
        await page.evaluate("unmarkPage()")
        return {
            "img": base64.b64encode(screenshot).decode(),
            "bboxes": bboxes,
        }

    async def annotate(self, state):
        marked_page = await self.mark_page.with_retry().ainvoke(state["page"])
        return {**state, **marked_page}

    @staticmethod
    def format_descriptions(state):
        labels = []
        for i, bbox in enumerate(state["bboxes"]):
            text = bbox.get("ariaLabel") or ""
            if not text.strip():
                text = bbox["text"]
            el_type = bbox.get("type")
            labels.append(f'{i} (<{el_type}/>): "{text}"')
        bbox_descriptions = "\nValid Bounding Boxes:\n" + "\n".join(labels)
        return {**state, "bbox_descriptions": bbox_descriptions}

    @staticmethod
    def parse(text: str) -> dict:
        action_prefix = "Action: "
        if not text.strip().split("\n")[-1].startswith(action_prefix):
            return {"action": "retry", "args": f"Could not parse LLM Output: {text}"}
        action_block = text.strip().split("\n")[-1]

        action_str = action_block[len(action_prefix):]
        split_output = action_str.split(" ", 1)
        if len(split_output) == 1:
            action, action_input = split_output[0], None
        else:
            action, action_input = split_output
        action = action.strip()
        if action_input is not None:
            action_input = [inp.strip().strip("[]") for inp in action_input.strip().split(";")]
        return {"action": action, "args": action_input}

    @staticmethod
    def update_scratchpad(state: AgentState):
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

    @staticmethod
    def select_tool(state: AgentState):
        action = state["prediction"]["action"]
        if action == "ANSWER":
            return END
        if action == "retry":
            return "agent"
        return action

    async def call_agent(self, question: str, page, max_steps: int = 150):
        event_stream = self.graph.astream(
            {
                "page": page,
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

async def main():
    web_voyager = WebVoyager()
    browser = await async_playwright().start()
    browser = await browser.chromium.launch(headless=False, args=None)
    page = await browser.new_page()
    _ = await page.goto("https://www.google.com")

    # Example usage
    res = await web_voyager.call_agent("Could you explain the WebVoyager paper (on arxiv)?", page)
    print(f"Final response: {res}")

    # Add more example calls here if needed

    await browser.close()

if __name__ == "__main__":
    asyncio.run(main())