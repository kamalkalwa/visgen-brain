from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, Set, List
from enum import Enum
from datetime import datetime, timedelta
import uuid
import copy
import networkx as nx
import matplotlib.pyplot as plt
from utils.logger import logger
# from work_environment.task import Task

class MessageType(Enum):
    TASK = "task"
    DATA = "data"
    QUERY = "query"
    RESPONSE = "response"
    EVENT = "event"

class ModuleMessageType(Dict[str, Dict[MessageType, List[str]]]):
    """Class representing different modules and their message types."""
    
    REASONING: Dict[MessageType, List[str]] = {
        MessageType.TASK: ["task_processing", "task_evaluation", "task_assignment"],
        MessageType.DATA: ["data_analysis", "data_validation"],
        MessageType.QUERY: ["query_execution", "query_analysis"],
        MessageType.RESPONSE: ["response_generation", "response_handling"],
        MessageType.EVENT: ["event_trigger", "event_logging"]
    }

    EXECUTION: Dict[MessageType, List[str]] = {
        MessageType.TASK: ["task_execution", "task_monitoring"],
        MessageType.DATA: ["data_collection", "data_storage"],
        MessageType.RESPONSE: ["response_sending", "response_receiving"],
        MessageType.QUERY: ["query_execution", "query_status"],
        MessageType.EVENT: ["event_start", "event_end"]
    }

    PLANNING: Dict[MessageType, List[str]] = {
        MessageType.TASK: ["create_plan", "update_plan", "delete_plan"],
        MessageType.DATA: ["retrieve_plan_data", "store_plan_data"],
        MessageType.RESPONSE: ["plan_creation_response", "plan_update_response"],
        MessageType.QUERY: ["query_plan_status", "query_plan_details"],
        MessageType.EVENT: ["plan_started", "plan_completed"]
    }

    PERCEPTION: Dict[MessageType, List[str]] = {
        MessageType.TASK: ["process_visual_input", "process_auditory_input", "process_textual_input"],
        MessageType.DATA: ["analyze_image_data", "analyze_audio_data", "analyze_text_data"],
        MessageType.RESPONSE: ["visual_processing_response", "auditory_processing_response", "text_processing_response"],
        MessageType.QUERY: ["query_perception_results", "query_attention_data"],
        MessageType.EVENT: ["perception_event_triggered", "perception_event_logged"]
    }

    KNOWLEDGE: Dict[MessageType, List[str]] = {
        MessageType.TASK: ["add_knowledge", "update_knowledge", "delete_knowledge"],
        MessageType.DATA: ["query_knowledge_graph", "infer_new_knowledge"],
        MessageType.RESPONSE: ["knowledge_addition_response", "knowledge_update_response"],
        MessageType.QUERY: ["query_knowledge_status", "query_knowledge_details"],
        MessageType.EVENT: ["knowledge_event_triggered", "knowledge_event_logged"]
    }

    LEARNING: Dict[MessageType, List[str]] = {
        MessageType.TASK: ["train_model", "make_prediction", "learn_from_experience"],
        MessageType.DATA: ["training_data", "prediction_data"],
        MessageType.RESPONSE: ["model_training_response", "prediction_response"],
        MessageType.QUERY: ["query_learning_status", "query_learning_results"],
        MessageType.EVENT: ["learning_event_triggered", "learning_event_logged"]
    }

    MEMORY: Dict[MessageType, List[str]] = {
        MessageType.TASK: ["store_memory", "retrieve_memory", "forget_memory"],
        MessageType.DATA: ["short_term_memory_data", "long_term_memory_data"],
        MessageType.RESPONSE: ["memory_store_response", "memory_retrieve_response"],
        MessageType.QUERY: ["query_memory_status", "query_memory_details"],
        MessageType.EVENT: ["memory_event_triggered", "memory_event_logged"]
    }

    # You can add more modules as needed
    

class Priority(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

class Status(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    FAILED = "failed"

class InterModuleMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str
    supported_types: Optional[str] = None
    description: str
    status: Status = Status.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    source: Optional[str] = None
    destination: Optional[str] = None
    priority: Optional[Priority] = Priority.MEDIUM
    data: Optional[Dict[str, Any]] = Field(default_factory=dict)
    parameters: Optional[Dict[str, Any]] = Field(default_factory=dict)
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)
    supported_types: Optional[str] = None
    task_type: Optional[str] = None
    actions: Optional[List[Dict[str, Any]]] = None
    
    # Task-specific fields
    assigned_to: Optional[str] = Field(default=None)
    deadline: Optional[datetime] = Field(default=None)
    estimated_time: Optional[timedelta] = Field(default_factory=lambda: timedelta(0))
    actual_time: Optional[timedelta] = Field(default_factory=lambda: timedelta(0))
    dependencies: Optional[Set[str]] = Field(default_factory=set)
    
    # Data processing fields
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    tool: Optional[str] = None

    def update_status(self, new_status: Status) -> None:
        self.status = new_status
        self.updated_at = datetime.utcnow()

    def add_dependency(self, dependency_id: str) -> None:
        self.dependencies.add(dependency_id)

    def update_time_spent(self, time_spent: timedelta) -> None:
        self.actual_time += time_spent
        self.updated_at = datetime.utcnow()

    class Config:
        extra = "forbid"  # This will raise an error if extra fields are provided

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert the InterModuleMessage instance to a dictionary with deep copy of mutable objects.
        """
        def deep_copy_value(value: Any) -> Any:
            if isinstance(value, (dict, list, set)):
                return copy.deepcopy(value)
            return value

        dict_representation = self.dict()
        for key, value in dict_representation.items():
            dict_representation[key] = deep_copy_value(value)
        
        return dict_representation

    def to_json(self) -> str:
        """
        Convert the InterModuleMessage instance to a JSON string.
        """
        return self.json()

def create_message(
    type: str,
    source: str,
    target: str,
    description: str,
    **kwargs
) -> InterModuleMessage: return InterModuleMessage(
    type=type,
    description=description,
    source=source,
    destination=target,
    **kwargs
)

# # Helper functions for creating specific types of messages
# def create_task_message(
#     source: str,
#     target: str,
#     description: str,
#     assigned_to: Optional[str] = None,
#     deadline: Optional[datetime] = None,
#     **kwargs
# ) -> InterModuleMessage:
#     return InterModuleMessage(
#         type=MessageType.TASK,
#         description=description,
#         source=source,
#         destination=target,
#         assigned_to=assigned_to,
#         deadline=deadline,
#         **kwargs
#     )

# def create_data_message(
#     source: str,
#     target: str,
#     description: str,
#     input_data: Dict[str, Any],
#     **kwargs
# ) -> InterModuleMessage:
#     return InterModuleMessage(
#         type=MessageType.DATA,
#         description=description,
#         source=source,
#         destination=target,
#         input_data=input_data,
#         **kwargs
#     )

# # Usage examples:
# task_message = create_task_message(
#     source="planner",
#     target="executor",
#     description="Implement new feature",
#     assigned_to="dev_team_1",
#     deadline=datetime.utcnow() + timedelta(days=7),
#     priority=Priority.HIGH,
#     metadata={"project_id": "PROJ-123"}
# )

# data_message = create_data_message(
#     source="sensor",
#     target="analyzer",
#     description="Process temperature data",
#     input_data={"temperature": 25.5, "humidity": 60},
#     metadata={"sensor_id": "TEMP-001", "location": "server_room_1"}
# )

# # To convert to a dict for passing between modules:
# message_dict = task_message.dict()

# # To recreate the object from a dict:
# recreated_message = InterModuleMessage(**message_dict)


class PlanGraph:
    def __init__(self):
        self.tasks: Dict[str, Task] = {}
        self.edges: Dict[str, Set[str]] = {}

    def add_task(self, task: InterModuleMessage):
        logger.debug(f"Adding task: {task}")
        self.tasks[task.id] = task
        self.edges[task.id] = set()

    def add_dependency(self, dependent_task_id: str, dependency_task_id: str):
        logger.debug(f"Adding dependency: {dependent_task_id} -> {dependency_task_id}")
        self.tasks[dependent_task_id].dependencies.add(dependency_task_id)
        self.edges[dependency_task_id].add(dependent_task_id)
        
    def print_graph(self):
        logger.info("Tasks:\n")
        for task_id, task in self.tasks.items():
            logger.info(f"Task ID: {task_id}, Description: {task.description}, Tool: {task.tool}, Dependencies: {task.dependencies}")
        
        logger.info("Dependencies:\n")
        for task_id, dependencies in self.edges.items():
            logger.info(f"Task ID: {task_id} -> Dependent on: {', '.join(dependencies) if dependencies else 'None'}")

    def draw_graph(self):
        G = nx.DiGraph()

        # Add nodes with attributes
        for task_id, task in self.tasks.items():
            G.add_node(task_id, description=task.description, tool=task.tool)

        # Add edges
        for task_id, dependencies in self.edges.items():
            for dep in dependencies:
                G.add_edge(dep, task_id)

        pos = nx.spring_layout(G)  # positions for all nodes

        # Draw nodes
        nx.draw_networkx_nodes(G, pos, node_size=7000, node_color='lightblue')

        # Draw edges
        nx.draw_networkx_edges(G, pos, edgelist=G.edges(), arrowstyle='-|>', arrowsize=20)

        # Draw labels
        labels = {task_id: f"{task_id}\n{G.nodes[task_id]['description']}\nTool: {G.nodes[task_id]['tool']}" for task_id in G.nodes()}
        nx.draw_networkx_labels(G, pos, labels, font_size=10)

        plt.title("Plan Graph")
        plt.show()

# class ToolsAvailable(Enum):
#     WEB_BROWSER = "WebBrowserTool"
#     DESKTOP = "DesktopTool"
#     FILE = "FileTool"
#     CHATGPT = "ChatGPTTool"
#     DATABASE = "DatabaseTool"
#     EMAIL = "EmailTool"
#     SOCIAL_MEDIA = "SocialMediaTool"
#     DATA_ANALYSIS = "DataAnalysisTool"
#     # ANTHROPIC = "AnthropicTool"
#     # GEMINI = "GeminiTool"
#     # OTHER = "OtherTool"


class ToolsAvailable(Enum):
    web_browser = "WebBrowser"
    desktop = "Desktop"
    file = "File"
    chatgpt = "ChatGPT"
    database = "Database"
    email = "Email"
    social_media = "SocialMedia"
    data_analysis = "DataAnalysis"
    voice = "Voice"
    web = "Web"
    # ANTHROPIC = "AnthropicTool"
    # GEMINI = "GeminiTool"
    # OTHER = "OtherTool"

class Modality(Enum):
    VISUAL = "visual"
    AUDITORY = "auditory"
    TEXTUAL = "textual"


class AtomicTask(InterModuleMessage):
    def __init__(self, id: str, description: str, estimated_time: timedelta, actions: List[Dict[str, Any]], **kwargs):
        super().__init__(id=id, description=description, estimated_time=estimated_time, **kwargs)
        self.actions = actions  # Ensure actions is defined here
        self.task_type = "atomic"

    class Config:
        arbitrary_types_allowed = True  # Allow arbitrary types