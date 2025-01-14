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
    status: Optional[Status] = Status.PENDING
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

# from integration.prompt_engine import plan_prompt, planner_llm
# from tenacity import retry, stop_after_attempt, wait_exponential
# from enum import Enum, auto
# from collections import defaultdict
# import asyncio
# import heapq

# import websockets
# import json
# from integration.websocket_server import GraphWebSocketServer
# from tools.tool_manager import ToolManager

# class NeuronNodeState(Enum):
#     IN_PROGRESS = "IN_PROGRESS"
#     PENDING = "PENDING"
#     COMPLETED = "COMPLETED"
#     FAILED = "FAILED" 

# class NeuronGraph:
#     def __init__(self, graph_ws_server: GraphWebSocketServer):
#         logger.info("Initializing NeuronGraph")
#         self.root = None
#         self.nodes: Dict[str, NeuronNode] = {}
#         self.node_edges: Dict[str, Set[str]] = {}
#         self.node_queues = defaultdict(list)
#         self.node_in_degree = defaultdict(int)
#         self.node_levels = defaultdict(int)
#         self.priority_map = {
#             Priority.HIGH: 0,
#             Priority.MEDIUM: 1,
#             Priority.LOW: 2,
#         }
#         self.task_id_counter = 0
#         self.graph_ws_server = graph_ws_server
    

#     async def send_graph_update(self):
#         logger.info("Sending graph update")
#         nodes = [{"id": node.id, "state": node.state.value, "description": node.task.description} for node in self.nodes.values()]
#         edges = [{"source": source, "target": target} for source, targets in self.node_edges.items() for target in targets]
#         await self.graph_ws_server.send_update({"nodes": nodes, "edges": edges})
#         logger.info("Graph update sent")

#     def get_next_task_id(self):
#         self.task_id_counter += 1
#         return str(self.task_id_counter)

#     async def add_node(self, node_or_task):
#         try:
#             logger.info(f"Adding node to graph: {node_or_task}")
#             if isinstance(node_or_task, AtomicTask):
#                 node = NeuronNode(node_or_task, self)
#             else:
#                 node = node_or_task
#             # ... rest of the method
#             if node.id is None:
#                 node.id = self.get_next_task_id()
#             logger.info(f"Adding node to graph: {node.id}")
#             self.nodes[node.id] = node
#             self.node_in_degree[node.id] = 0
#             self.node_levels[node.id] = 0
#             self.node_edges[node.id] = set()
#             # self.node_queues[self.priority_map[node.task.priority]].append(node)
#             heapq.heappush(self.node_queues[self.priority_map[node.task.priority]], (-self.priority_map[node.task.priority], node.id))

#             logger.debug(f"Node {node.id} added with priority {node.task.priority}")
#             await self.send_graph_update()
#             return node
#         except Exception as e:
#             logger.error(f"Error adding node: {str(e)}")
#             raise

#     def set_root(self, node):
#         try:
#             logger.info(f"Setting root node: {node.id}")
#             self.root = node
#         except Exception as e:
#             logger.error(f"Error setting root node: {str(e)}")
#             raise

#     def detect_cycle(self):
#         try:
#             logger.debug("Detecting cycle in graph")
#             visited = set()
#             rec_stack = set()

#             def dfs_cycle(node):
#                 visited.add(node)
#                 rec_stack.add(node)

#                 for neighbor in self.node_edges[node]:
#                     if neighbor not in visited:
#                         if dfs_cycle(neighbor):
#                             return True
#                     elif neighbor in rec_stack:
#                         return True

#                 rec_stack.remove(node)
#                 return False

#             for node in self.nodes:
#                 if node not in visited:
#                     if dfs_cycle(node):
#                         return True
#             return False
#         except Exception as e:
#             logger.error(f"Error detecting cycle: {str(e)}")
#             raise

#     """
#     Add a dependency to the graph.
#     dependent_node_id is the task that depends on the dependency_node_id
#     """
#     async def add_dependency(self, dependency_node_id: str, dependent_node_id: str):
#         try:
#             logger.info(f"Adding dependency: {dependency_node_id} -> {dependent_node_id}")
#             if dependent_node_id == dependency_node_id:
#                 logger.warning("A task cannot depend on itself")
#                 return
            
#             if dependent_node_id in self.node_edges[dependency_node_id]:
#                 logger.warning(f"Dependency already exists: {dependency_node_id} -> {dependent_node_id}")
#                 return
            
#             if dependency_node_id in self.get_all_dependencies(dependent_node_id):
#                 logger.error(f"Adding this dependency would create a cycle: {dependency_node_id} -> {dependent_node_id}")
#                 raise RecursionError(f"Adding this dependency would create a cycle: {dependency_node_id} -> {dependent_node_id}")

#             if self.detect_cycle():
#                 logger.error("Cycle detected, removing dependency")
#                 self.node_edges[dependency_node_id].remove(dependent_node_id)
#                 raise RecursionError("Adding this dependency would create a cycle")

#             self.node_edges[dependency_node_id].add(dependent_node_id)
#             self.node_in_degree[dependent_node_id] += 1
#             self.update_levels(dependent_node_id)
#             await self.send_graph_update()
#             logger.debug(f"Dependency added successfully: {dependency_node_id} -> {dependent_node_id}")
#         except Exception as e:
#             logger.error(f"Error adding dependency: {str(e)}")
#             raise

#     def get_all_dependencies(self, node_id: str, visited: Set[str] = set()) -> Set[str]:
#         try:
#             logger.debug(f"Getting all dependencies for node: {node_id}")
#             if node_id in visited:
#                 return set()
#             visited.add(node_id)
#             return set(self.node_edges[node_id]) | set().union(*(self.get_all_dependencies(dep, visited) for dep in self.node_edges[node_id]))
#         except Exception as e:
#             logger.error(f"Error getting dependencies for node {node_id}: {str(e)}")
#             raise

#     def remove_dependency(self, dependency_node_id: str, dependent_node_id: str):
#         try:
#             logger.info(f"Removing dependency: {dependency_node_id} -> {dependent_node_id}")
#             self.node_edges[dependency_node_id].remove(dependent_node_id)
#             self.node_in_degree[dependent_node_id] -= 1
#             logger.debug(f"Dependency removed successfully: {dependency_node_id} -> {dependent_node_id}")
#             self.update_levels(dependent_node_id)
#         except KeyError:
#             logger.warning(f"Dependency {dependency_node_id} -> {dependent_node_id} not found")
#         except Exception as e:
#             logger.error(f"Error removing dependency: {str(e)}")
#             raise

#     def update_levels(self, start_node_id):
#         try:
#             logger.info(f"Updating levels starting from node: {start_node_id}")
#             queue = [start_node_id]
#             visited = set()
#             while queue:
#                 node_id = queue.pop(0)
#                 if node_id in visited:
#                     continue
#                 visited.add(node_id)
                
#                 # Calculate the new level for this node
#                 dependencies = [dep for dep in self.node_edges.keys() if node_id in self.node_edges[dep]]
#                 max_dep_level = max([self.node_levels.get(dep, -1) for dep in dependencies] + [-1])
#                 new_level = max_dep_level + 1
                
#                 if new_level != self.node_levels[node_id]:
#                     old_level = self.node_levels[node_id]
#                     self.node_levels[node_id] = new_level
                    
#                     # Remove from old queue and add to new queue
#                     if old_level in self.node_queues:
#                         self.node_queues[old_level] = [
#                             (p, t) for p, t in self.node_queues[old_level] if t != node_id
#                         ]
#                         if not self.node_queues[old_level]:
#                             del self.node_queues[old_level]
#                         else:
#                             heapq.heapify(self.node_queues[old_level])
                    
#                     heapq.heappush(self.node_queues[new_level], 
#                                 (-self.priority_map[self.nodes[node_id].task.priority], node_id))
                    
#                     # Add nodes that depend on this node to the queue
#                     dependents = [n for n in self.node_edges[node_id]]
#                     queue.extend(dependents)
            
#             logger.debug(f"Updated levels: {self.node_levels}")
#         except Exception as e:
#             logger.error(f"Error updating levels: {str(e)}")
#             raise

#     async def handle_completed_task(self, node_id: str):
#         try:
#             logger.info(f"Handling completed task: {node_id}")
#             self.nodes[node_id].state = NeuronNodeState.COMPLETED
            
#             # Update dependencies and in-degree for all nodes
#             dependent_nodes = self.node_edges[node_id]
#             for dependent_node in dependent_nodes:
#                 logger.debug(f"Dependent node: {dependent_node}, for parent node: {node_id}")
#                 self.node_in_degree[dependent_node] -= 1
#                 logger.debug(f"Updated in-degree for node {dependent_node}: {self.node_in_degree[dependent_node]}")
                
#                 # If a node now has no dependencies, add it to the execution queue
#                 if self.node_in_degree[dependent_node] == 0:
#                     level = self.node_levels[dependent_node]
#                     priority = self.priority_map[self.nodes[dependent_node].task.priority]
#                     heapq.heappush(self.node_queues[level], (-priority, dependent_node))
#                     logger.debug(f"Added node {dependent_node} to execution queue at level {level}")
#             await self.send_graph_update()
#             logger.info(f"Task {node_id} marked as completed and dependencies updated")
#         except Exception as e:
#             logger.error(f"Error handling completed task: {str(e)}")
#             raise

#     async def execute_next_node(self):
#         try:
#             logger.debug("Executing next node")
#             for level in sorted(self.node_queues.keys()):
#                 while self.node_queues[level]:
#                     _, node_id = heapq.heappop(self.node_queues[level])
#                     if node_id in self.nodes:
#                         node = self.nodes[node_id]
#                         logger.debug(f"Considering node {node_id} in state {node.state}")
#                         if node.state == NeuronNodeState.COMPLETED:
#                             logger.info(f"Skipping already completed node: {node_id}")
#                             continue
#                         elif node.state in [NeuronNodeState.PENDING, NeuronNodeState.FAILED]:
#                             if self.node_in_degree.get(node_id, 0) == 0:
#                                 await self.execute_node(node_id)
#                                 return True
#                             else:
#                                 logger.debug(f"Node {node_id} has unmet dependencies (in-degree: {self.node_in_degree[node_id]}), pushing back to queue")
#                                 heapq.heappush(self.node_queues[level], (0, node_id))
#                         else:
#                             logger.warning(f"Node {node_id} in unexpected state: {node.state}")
#                     else:
#                         logger.warning(f"Node {node_id} not found in self.nodes")
            
#             if any(self.node_queues.values()):
#                 logger.warning("All remaining tasks have unmet dependencies")
#             return False
#         except Exception as e:
#             logger.error(f"Error executing next node: {str(e)}")
#             raise

#     async def execute_node(self, node_id: str):
#         try:
#             logger.info(f"Executing node: {node_id} in state: {self.nodes[node_id].state}")
#             if node_id in self.nodes and self.nodes[node_id].state in [NeuronNodeState.PENDING, NeuronNodeState.FAILED]:
#                 success = await self.nodes[node_id].run()
#                 if success:
#                     logger.info(f"Task '{self.nodes[node_id].task.description}' completed successfully.")
#                     # await self.handle_completed_task(node_id)
#                 else:
#                     logger.error(f"Task '{self.nodes[node_id].task.description}' failed.")
#                     self.delete_node(node_id)
#             else:
#                 logger.warning(f"Task '{self.nodes[node_id].task.description}' is not in a valid state")
#             await self.send_graph_update()
#         except Exception as e:
#             logger.error(f"Error executing node: {str(e)}")
#             raise

#     async def execute_nodes_concurrently(self):
#         try:
#             logger.info("Executing nodes concurrently")
#             while await self.execute_next_node():
#                 pass
#             if any(self.node_queues.values()):
#                 logger.error("Unable to complete all tasks due to unmet dependencies")
#         except Exception as e:
#             logger.error(f"Error executing nodes concurrently: {str(e)}")
#             raise

#     def delete_node(self, node_id: str):
#         try:
#             logger.info(f"Deleting node: {node_id}")
#             if node_id not in self.nodes:
#                 logger.warning(f"Node {node_id} not found in graph")
#                 return

#             node = self.nodes[node_id]
            
#             # Remove the node from the graph
#             del self.nodes[node_id]
#             del self.node_in_degree[node_id]
#             del self.node_levels[node_id]
#             del self.node_edges[node_id]

#             # Remove the node from priority queues
#             for queue in self.node_queues.values():
#                 queue = [n for n in queue if n.id != node_id]

#             # Update dependents
#             for other_node_id, edges in self.node_edges.items():
#                 if node_id in edges:
#                     edges.remove(node_id)
#                     self.node_in_degree[other_node_id] -= 1

#             # update dependencies
#             for dependent_id in self.node_edges[node_id]:
#                 self.remove_dependency(node_id, dependent_id)

#             # If the deleted node was the root, set root to None
#             if self.root and self.root.id == node_id:
#                 self.root = None

#             # Remove the node from the graph
#             self.graph.remove_node(node_id)

#             logger.debug(f"Deleted node {node_id} and updated graph")
#         except Exception as e:
#             logger.error(f"Error deleting node: {str(e)}")
#             raise

#     async def run(self):
#         try:
#             logger.info("Starting graph execution")
#             if not self.root:
#                 raise ValueError("Root node not set")
#             # await self.root.run()
#             await self.execute_nodes_concurrently()
#         except Exception as e:
#             logger.error(f"Error running graph: {str(e)}")
#             raise

# class NeuronNode:
#     def __init__(self, task: AtomicTask, graph: NeuronGraph):
#         logger.info(f"Initializing NeuronNode with task: {task.id}")
#         self.graph = graph
#         self.id = task.id
#         self.task = task
#         self.state: NeuronNodeState = NeuronNodeState.PENDING
#         self.success_count = 0
#         self.failure_count = 0
#         self.valid_transitions = {
#             NeuronNodeState.PENDING: [NeuronNodeState.IN_PROGRESS, NeuronNodeState.FAILED],
#             NeuronNodeState.IN_PROGRESS: [NeuronNodeState.COMPLETED, NeuronNodeState.FAILED],
#             NeuronNodeState.COMPLETED: [],
#             NeuronNodeState.FAILED: [NeuronNodeState.PENDING],
#         }
#         self.tool_manager = ToolManager()

#     def set_state(self, new_state: NeuronNodeState):
#         try:
#             logger.debug(f"Setting node: {self.id} state from {self.state} to {new_state}")
#             if new_state in self.valid_transitions[self.state]:
#                 self.state = new_state
#                 logger.debug(f"Node: {self.id} state set to {self.state}")
#             else:
#                 raise ValueError(f"Invalid transition for node: {self.id} from {self.state} to {new_state}")
#         except Exception as e:
#             logger.error(f"Error setting node: {self.id} state: {str(e)}")
#             raise

#     @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
#     async def create_subtasks(self):
#         logger.info(f"Creating subtasks for task: {self.task.id}")
#         try:
#             prompt = plan_prompt(self.task.__dict__)
#             tasks_response = await self.call_llm(prompt)
#             logger.debug(f"Planner LLM subtasks response: {tasks_response}")
#             tasks = tasks_response['plan'] if isinstance(tasks_response, dict) and 'plan' in tasks_response else tasks_response
            
#             if not isinstance(tasks, list):
#                 raise ValueError("LLM response is not a list of tasks")
            
#             # Skip subtask creation if there's only one task
#             if len(tasks) <= 1:
#                 logger.info(f"Only one or no subtasks returned for task {self.task.id}. Skipping subtask creation.")
#                 return
            
#             # Create a mapping of LLM-provided task IDs to new sequential IDs
#             id_mapping = {task['task_id']: self.graph.get_next_task_id() for task in tasks}
            
#             for task in tasks:
#                 if not all(key in task for key in ['task_id', 'description', 'estimated_duration']):
#                     logger.warning(f"Skipping invalid task: {task}")
#                     continue
                
#                 # Use the new sequential ID instead of the LLM-provided one
#                 new_task_id = id_mapping[task['task_id']]
                
#                 # Add the parent node as a dependency if there are no other dependencies
#                 dependencies = [id_mapping.get(dep, dep) for dep in task.get('dependencies', [])]
#                 # Add the parent node as a dependency if there are no other dependencies and it's not the root node
#                 if not dependencies and self.id != new_task_id and self.id != self.graph.root.id:
#                     dependencies.append(self.id)
                
#                 atomic_task = AtomicTask(
#                     id=new_task_id,
#                     description=task['description'],
#                     estimated_time=timedelta(minutes=int(task['estimated_duration'])),
#                     actions=task.get('actions', []),
#                     type=MessageType.TASK.value,
#                     status=Status.PENDING,
#                     priority=Priority.MEDIUM,
#                     data={'dependencies': dependencies}
#                 )
#                 node = NeuronNode(atomic_task, self.graph)
#                 logger.debug(f"Created atomic task: {atomic_task}")
#                 await self.graph.add_node(node)
#                 logger.debug(f"Added atomic task to graph: {self.graph.nodes}")
                
#                 # Update dependencies
#                 for dep_id in dependencies:
#                     if dep_id in self.graph.nodes:
#                         await self.graph.add_dependency(dep_id, new_task_id)
#                     else:
#                         logger.warning(f"Dependency {dep_id} not found in graph for task {new_task_id}")
            
#             logger.debug(f"Added dependencies to graph: {self.graph.node_edges}")
#         except Exception as e:
#             logger.error(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
#             await self.handle_subtask_creation_error(e)

#     async def handle_subtask_creation_error(self, e):
#         try:
#             logger.error(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
#             if isinstance(e, RecursionError):
#                 logger.error(f"Cycle detected while adding dependencies for task '{self.task.description}'")
#                 for dep_id in self.graph.node_edges[self.id]:
#                     self.graph.remove_dependency(self.id, dep_id)
#                 raise RecursionError(f"Cycle detected while adding dependencies for task '{self.task.description}'")
#             else:
#                 raise ValueError(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
#         except Exception as e:
#             logger.error(f"Error handling subtask creation error: {str(e)}")
#             raise

#     @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
#     async def run_task(self):
#         logger.debug(f"Running task: {self.task.id}")
#         try:
#             # Implement task execution logic here
#             # For example, fetching video content, summarizing, etc.
#             if self.task.actions:
#                 logger.info(f"Executing task: {self.task.id} - {self.task.description}")
#                 # tool_name = task.tool
#                 # tool_params = task.params
#                 for action in self.task.actions:
#                     logger.info(f"Executing action: {action}")
#                     result = await self.tool_manager.execute_action(action)
#                     logger.info(f"Action result: {result}")
#                     logger.debug(f"Task result: {result}")
#                 return True
#             else:
#                 logger.info(f"No actions to execute for task: {self.task.id} - {self.task.description}")
#                 return True
#         except Exception as e:
#             logger.error(f"Error executing task: {str(e)}")
#             return False

#     @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
#     async def run(self):
#         logger.info(f"Running node: {self.task.id}")
#         try:
#             self.set_state(NeuronNodeState.IN_PROGRESS)
#             try:
#                 await self.create_subtasks()
#             except Exception as e:
#                 logger.error(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
#                 await self.handle_subtask_creation_error(e)
#                 raise
#             try:
#                 success = await self.run_task()
#             except Exception as e:
#                 logger.error(f"Error executing task '{self.task.description}': {str(e)}")
#                 await self.handle_task_execution_error(e)
#                 raise

#             if success:
#                 logger.info(f"Task '{self.task.description}' completed successfully.")
#                 self.set_state(NeuronNodeState.COMPLETED)
#                 await self.graph.handle_completed_task(self.id)  # Add this line
#                 self.success_count += 1
#             else:
#                 logger.error(f"Task '{self.task.description}' failed.")
#                 self.set_state(NeuronNodeState.FAILED)
#                 self.failure_count += 1
#                 await self.handle_failure()
#             return success
#         except Exception as e:
#             logger.error(f"Error running task '{self.task.description}': {str(e)}")
#             self.set_state(NeuronNodeState.FAILED)
#             await self.handle_failure()

#     @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
#     async def call_llm(self, prompt):
#         logger.debug(f"Calling LLM with prompt: {prompt}")
#         try:
#             return await planner_llm(prompt)
#         except Exception as e:
#             logger.error(f"LLM call failed: {str(e)}")
#             raise

#     async def handle_failure(self):
#         logger.warning(f"Handling failure for task: {self.task.id}")
#         try:
#             prompt = f"Task '{self.task.description}' failed. Should I retry, delete, or create new subtasks?"
#             decision = await self.call_llm(prompt)
#             if "retry" in decision:
#                 logger.info(f"Retrying task: {self.task.id}")
#                 self.set_state(NeuronNodeState.PENDING)
#                 await self.run()
#             elif "delete" in decision:
#                 logger.info(f"Deleting task: {self.task.id}")
#                 self.delete_node()
#             elif "create new subtasks" in decision:
#                 logger.info(f"Creating new subtasks for: {self.task.id}")
#                 await self.create_subtasks()
#             await self.graph.send_graph_update()
#         except Exception as e:
#             logger.error(f"Failed to handle failure for task '{self.task.description}': {str(e)}")
#             if isinstance(e, RecursionError):
#                 logger.error(f"Cycle detected while adding dependencies for task '{self.task.description}'")
#                 await self.create_subtasks()
#             else:
#                 self.set_state(NeuronNodeState.FAILED)
#                 raise

#     def delete_node(self):
#         try:
#             logger.info(f"Deleting node: {self.task.id}")
#             self.graph.delete_node(self.id)
#         except Exception as e:
#             logger.error(f"Error deleting node '{self.task.description}': {str(e)}")
#             raise

# class NeuronModule:
#     def __init__(self, graph_ws_server: GraphWebSocketServer):
#         logger.info("Initializing NeuronModule")
#         self.neuron_graph = NeuronGraph(graph_ws_server)

#     @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
#     async def plan(self, atomic_task: AtomicTask):
#         logger.info(f"Planning for description: {atomic_task.description}")
#         try:
#             root_node = NeuronNode(atomic_task, self.neuron_graph)
#             await self.neuron_graph.add_node(root_node)
#             self.neuron_graph.set_root(root_node)
#             await self.neuron_graph.run()
#         except Exception as e:
#             logger.error(f"Error planning and executing tasks: {str(e)}")
#             raise

# import http.server
# import socketserver
# import threading
# import webbrowser

# class NeuronAgent:
#     def __init__(self):
#         logger.info("Initializing NeuronAgent")
#         self.graph_ws_server = GraphWebSocketServer()
#         self.neuron_module = NeuronModule(self.graph_ws_server)
#         self.ws_server_task = None

#     class CORSRequestHandler(http.server.SimpleHTTPRequestHandler):
#         def end_headers(self):
#             self.send_header('Access-Control-Allow-Origin', '*')
#             super().end_headers()

#     @staticmethod
#     def start_http_server():
#         PORT = 8000
#         Handler = NeuronAgent.CORSRequestHandler
#         with socketserver.TCPServer(("", PORT), Handler) as httpd:
#             print(f"Serving at port {PORT}")
#             httpd.serve_forever()

#     async def start_servers(self):
#         self.ws_server_task = asyncio.create_task(self.graph_ws_server.run_server())
#         await asyncio.sleep(2)  # Give the server a moment to start
#         logger.info("WebSocket server start task created and awaited")
        
#         # Start HTTP server in a separate thread
#         self.http_server_thread = threading.Thread(target=self.start_http_server, daemon=True)
#         self.http_server_thread.start()
#         logger.info("HTTP server thread started")
        
#         # Wait a moment for both servers to be ready
#         await asyncio.sleep(1)
        
#         # Open the visualization in the default web browser
#         webbrowser.open('http://localhost:8000/templates/graph_visualizer.html')
#         logger.info("Opened graph visualizer in web browser")

#     async def stop_servers(self):
#         if self.ws_server_task:
#             self.ws_server_task.cancel()
#             await self.ws_server_task
#         logger.info("Servers stopped")

#     async def wait_for_client(self):
#         while not self.graph_ws_server.clients:
#             await asyncio.sleep(0.1)
#         logger.info("Client connected, starting task execution")

#     async def plan_and_execute(self, atomic_task: AtomicTask):
#         try:
#             logger.info(f"Planning and executing for description: {atomic_task.description}")

#             await self.start_servers()
#             await self.wait_for_client()
#             await self.neuron_module.plan(atomic_task)
#         except Exception as e:
#             logger.error(f"Error planning and executing tasks: {str(e)}")
#             raise
#         finally:
#             await self.stop_servers()

            