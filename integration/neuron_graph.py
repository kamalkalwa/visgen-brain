from integration.prompt_engine import plan_prompt, planner_llm
from tenacity import retry, stop_after_attempt, wait_exponential
from enum import Enum, auto
from collections import defaultdict
import asyncio
import heapq
from utils.logger import logger
from typing import Dict, Any, Optional, Set, List
from enum import Enum
from datetime import datetime, timedelta
import websockets
import json
from integration.websocket_server import GraphWebSocketServer
from tools.tool_manager import ToolManager

from integration.data_models import Priority, AtomicTask, MessageType, Status

class NeuronNodeState(Enum):
    IN_PROGRESS = "IN_PROGRESS"
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class NeuronGraph:
    def __init__(self, graph_ws_server: GraphWebSocketServer):
        logger.info("Initializing NeuronGraph")
        # self.root = None
        self.nodes: Dict[str, NeuronNode] = {}
        self.node_edges: Dict[str, Set[str]] = {}
        self.node_queues = defaultdict(list)
        self.node_in_degree = defaultdict(int)
        self.node_levels = defaultdict(int)
        self.priority_map = {
            Priority.HIGH: 0,
            Priority.MEDIUM: 1,
            Priority.LOW: 2,
        }
        self.task_id_counter = 0
        self.graph_ws_server = graph_ws_server
        self._queue_index = defaultdict(int)

    async def send_graph_update(self):
        logger.info(f"Sending graph update nodes: {self.nodes} edges: {self.node_edges} node_levels: {self.node_levels} node_in_degree: {self.node_in_degree} node_queues: {self.node_queues}")
        nodes = [{"id": node.id, "state": node.state.value, "description": node.task.description} for node in self.nodes.values()]
        edges = [{"source": source, "target": target} for source, targets in self.node_edges.items() for target in targets]
        await self.graph_ws_server.send_update({"nodes": nodes, "edges": edges})
        logger.info("Graph update sent")

    def get_next_task_id(self):
        self.task_id_counter += 1
        return str(self.task_id_counter)

    # async def add_node(self, node_or_task):
    #     try:
    #         logger.info(f"Adding node to graph: {node_or_task}")
    #         if isinstance(node_or_task, AtomicTask):
    #             node = NeuronNode(node_or_task, self)
    #         else:
    #             node = node_or_task
    #         # ... rest of the method
    #         if node.id is None:
    #             node.id = self.get_next_task_id()
    #         logger.info(f"Adding node to graph: {node.id}")
    #         self.nodes[node.id] = node
    #         self.node_in_degree[node.id] = 0
    #         self.node_levels[node.id] = 0
    #         self.node_edges[node.id] = set()
    #         # self.node_queues[self.priority_map[node.task.priority]].append(node)
    #         heapq.heappush(self.node_queues[self.priority_map[node.task.priority]], (-self.priority_map[node.task.priority], node.id))

    #         logger.debug(f"Node {node.id} added with priority {node.task.priority}")
    #         await self.update_levels(node.id)
    #         # await self.send_graph_update()
    #         return node
    #     except Exception as e:
    #         logger.error(f"Error adding node: {str(e)}")
    #         raise

    async def add_node(self, node_or_task, parent_id: str = None) -> 'NeuronNode':
        """
        Add a node to the graph with optional parent dependency.
        If parent_id is provided, node becomes child of that parent.
        If no parent_id, node is added as root at level 0.
        """
        try:
            # Convert task to node if needed
            node = (NeuronNode(node_or_task, self) 
                   if isinstance(node_or_task, AtomicTask) 
                   else node_or_task)

            # Generate ID if none exists
            if node.id is None:
                node.id = self.get_next_task_id()

            # Initialize base node data
            self.nodes[node.id] = node
            self.node_edges[node.id] = set()
            self.node_in_degree[node.id] = 0
            priority = self.priority_map[node.task.priority]

            if parent_id:
                # Validate parent exists
                if parent_id not in self.nodes:
                    raise ValueError(f"Parent node {parent_id} does not exist")
                
                # Set up child node
                parent_level = self.node_levels[parent_id]
                self.node_levels[node.id] = parent_level + 1
                self.node_in_degree[node.id] = 1
                self.node_edges[parent_id].add(node.id)
                level = parent_level + 1
                
                logger.debug(f"Added child node {node.id} under parent {parent_id}")
            else:
                # Set up root node
                self.node_levels[node.id] = 0
                self.node_in_degree[node.id] = 0
                level = 0
                
                logger.debug(f"Added root node {node.id}")

            # # Add to appropriate queue
            # if level not in self.node_queues:
            #     self.node_queues[level] = []
            # heapq.heappush(self.node_queues[level], (-priority, node.id))

            # await self.update_levels(node.id)

            self._add_to_queue(self.node_queues[level], node.id, -priority, level)
            return node

        except Exception as e:
            logger.error(f"Error adding node: {str(e)}")
            raise

    # def set_root(self, node):
    #     try:
    #         logger.info(f"Setting root node: {node.id}")
    #         self.root = node
    #     except Exception as e:
    #         logger.error(f"Error setting root node: {str(e)}")
    #         raise

    def detect_cycle(self):
        try:
            logger.debug("Detecting cycle in graph")
            visited = set()
            rec_stack = set()

            def dfs_cycle(node):
                visited.add(node)
                rec_stack.add(node)

                for neighbor in self.node_edges[node]:
                    if neighbor not in visited:
                        if dfs_cycle(neighbor):
                            return True
                    elif neighbor in rec_stack:
                        return True

                rec_stack.remove(node)
                return False

            for node in self.nodes:
                if node not in visited:
                    if dfs_cycle(node):
                        return True
            return False
        except Exception as e:
            logger.error(f"Error detecting cycle: {str(e)}")
            raise

    def validate_graph_state(self):
        """Validate and fix graph state inconsistencies"""
        logger.info("Validating graph state")
        
        # Check for nodes with incorrect in_degree
        for node_id in self.nodes:
            actual_dependencies = len([dep for dep in self.node_edges.keys() if node_id in self.node_edges[dep]])
            if actual_dependencies != self.node_in_degree[node_id]:
                logger.error(f"Node {node_id} has incorrect in_degree. Expected: {actual_dependencies}, Got: {self.node_in_degree[node_id]}")
                self.node_in_degree[node_id] = actual_dependencies
        
        # Check for orphaned dependencies
        for source, targets in self.node_edges.items():
            if source not in self.nodes:
                logger.error(f"Found orphaned edge source: {source}")
                del self.node_edges[source]
            for target in targets.copy():
                if target not in self.nodes:
                    logger.error(f"Found orphaned edge target: {target}")
                    self.node_edges[source].remove(target)

    """
    Add a dependency to the graph.
    dependent_node_id is the task that depends on the dependency_node_id
    """
    async def add_dependency(self, dependency_node_id: str, dependent_node_id: str):
        try:
            logger.info(f"Adding dependency: {dependency_node_id} -> {dependent_node_id}")
            # Validate both nodes exist
            if dependency_node_id not in self.nodes:
                logger.error(f"Dependency node {dependency_node_id} does not exist")
                return
            if dependent_node_id not in self.nodes:
                logger.error(f"Dependent node {dependent_node_id} does not exist")
                return
            if dependent_node_id == dependency_node_id:
                logger.warning("A task cannot depend on itself")
                return
            
            if dependent_node_id in self.node_edges[dependency_node_id]:
                logger.warning(f"Dependency already exists: {dependency_node_id} -> {dependent_node_id}")
                return
            
            if dependency_node_id in self.get_all_dependencies(dependent_node_id):
                logger.error(f"Adding this dependency would create a cycle: {dependency_node_id} -> {dependent_node_id}")
                raise RecursionError(f"Adding this dependency would create a cycle: {dependency_node_id} -> {dependent_node_id}")

            if self.detect_cycle():
                logger.error("Cycle detected, removing dependency")
                self.node_edges[dependency_node_id].remove(dependent_node_id)
                raise RecursionError("Adding this dependency would create a cycle")
            if not self.node_edges[dependency_node_id]:
                self.node_edges[dependency_node_id] = set()
            self.node_edges[dependency_node_id].add(dependent_node_id)
            if self.node_in_degree.get(dependent_node_id) is None:
                self.node_in_degree[dependent_node_id] = 0
            self.node_in_degree[dependent_node_id] += 1
            await self.update_levels(dependent_node_id)
            # await self.send_graph_update()
            logger.debug(f"Dependency added successfully: {dependency_node_id} -> {dependent_node_id}")
        except Exception as e:
            logger.error(f"Error adding dependency: {str(e)}")
            raise

    def get_all_dependencies(self, node_id: str, visited: Set[str] = set()) -> Set[str]:
        try:
            logger.debug(f"Getting all dependencies for node: {node_id}")
            if node_id in visited:
                return set()
            visited.add(node_id)
            return set(self.node_edges[node_id]) | set().union(*(self.get_all_dependencies(dep, visited) for dep in self.node_edges[node_id]))
        except Exception as e:
            logger.error(f"Error getting dependencies for node {node_id}: {str(e)}")
            raise

    async def remove_dependency(self, dependency_node_id: str, dependent_node_id: str):
        try:
            logger.info(f"Removing dependency: {dependency_node_id} -> {dependent_node_id}")
            self.node_edges[dependency_node_id].remove(dependent_node_id)
            self.node_in_degree[dependent_node_id] -= 1
            logger.debug(f"Dependency removed successfully: {dependency_node_id} -> {dependent_node_id}")
            await self.update_levels(dependent_node_id)
        except KeyError:
            logger.warning(f"Dependency {dependency_node_id} -> {dependent_node_id} not found")
        except Exception as e:
            logger.error(f"Error removing dependency: {str(e)}")
            raise

    # async def update_levels(self, start_node_id):
    #     try:
    #         logger.info(f"Updating levels starting from node: {start_node_id}")
    #         queue = [start_node_id]
    #         visited = set()
    #         while queue:
    #             node_id = queue.pop(0)
    #             if node_id in visited:
    #                 continue
    #             visited.add(node_id)
                
    #             # Calculate the new level for this node
    #             dependencies = [dep for dep in self.node_edges.keys() if node_id in self.node_edges[dep]]
    #             logger.debug(f"Dependencies for node {node_id}: {dependencies}")
    #             max_dep_level = max([self.node_levels.get(dep, -1) for dep in dependencies] + [-1])
    #             new_level = max_dep_level + 1
                
    #             if new_level != self.node_levels[node_id]:
    #                 old_level = self.node_levels[node_id]
    #                 self.node_levels[node_id] = new_level
                    
    #                 # Remove from old queue and add to new queue
    #                 if old_level in self.node_queues:
    #                     logger.debug(f"Removing node {node_id} from old queue at level {old_level}")
    #                     self.node_queues[old_level] = [
    #                         (p, t) for p, t in self.node_queues[old_level] if t != node_id
    #                     ]
    #                     if not self.node_queues[old_level]:
    #                         del self.node_queues[old_level]
    #                     else:
    #                         heapq.heapify(self.node_queues[old_level])
                    
    #                 logger.debug(f"Adding node {node_id} to new queue at level {new_level}")
    #                 heapq.heappush(self.node_queues[new_level], 
    #                             (-self.priority_map[self.nodes[node_id].task.priority], node_id))
                    
    #                 # Add nodes that depend on this node to the queue
    #                 dependents = [n for n in self.node_edges[node_id]]
    #                 queue.extend(dependents)
            
    #         logger.debug(f"Updated levels: {self.node_levels}")
    #         await self.send_graph_update()
    #     except Exception as e:
    #         logger.error(f"Error updating levels: {str(e)}")
    #         raise

    async def update_levels(self, start_node_id):
        try:
            logger.info(f"Updating levels starting from node: {start_node_id} with current levels: {self.node_levels}")
            self._log_graph_state()
            queue = [(start_node_id, 0)]  # Add initial level
            visited = set()
            level_changes = {}  # Track level changes for batch updates
            
            # Verify node exists in levels dict
            if start_node_id not in self.node_levels:
                logger.warning(f"Node {start_node_id} not found in node_levels")
                return

            while queue:
                node_id, min_level = queue.pop(0)
                if node_id in visited:
                    continue
                visited.add(node_id)
                
                # Verify node exists before processing
                if node_id not in self.node_levels:
                    logger.warning(f"Skipping node {node_id} - not found in node_levels")
                    continue
                # Calculate the new level for this node
                dependencies = [dep for dep in self.node_edges.keys() if node_id in self.node_edges[dep]]
                logger.debug(f"Current state - node_levels: {self.node_levels}")
                logger.debug(f"Dependencies for node {node_id}: {dependencies}")
                max_dep_level = max([self.node_levels.get(dep, -1) for dep in dependencies] + [min_level - 1])
                logger.debug(f"Current state - node_levels: {self.node_levels}")
                new_level = max_dep_level + 1
                logger.debug(f"Current state - node_levels: {self.node_levels}")
                self.node_in_degree[node_id] = sum(1 for dep in dependencies if self.nodes[dep].state != NeuronNodeState.COMPLETED)
                logger.debug(f"Calculated new level for node {node_id}: {new_level}, current level: {self.node_levels[node_id]}")

                if new_level != self.node_levels[node_id]:
                    logger.debug(f"Updating level for node {node_id} from {self.node_levels[node_id]} to {new_level}")
                    # First remove from old level
                    self._remove_from_level(self.node_levels[node_id], node_id)
                    
                    # Then update level and queue
                    level_changes[node_id] = (self.node_levels[node_id], new_level)
                    # self.node_levels[node_id] = new_level
                    
                    # Add dependents to queue with minimum level constraint
                    dependents = [n for n in self.node_edges[node_id]]
                    logger.debug(f"Dependents for node {node_id}: {dependents}")
                    queue.extend((n, new_level + 1) for n in dependents)
                else:
                    logger.debug(f"Node {node_id} is already at the correct level")
                    logger.debug(f"Current state - node_levels: {self.node_levels}")
                    # check if node is in queue
                    if not any(n == node_id for _, n in self.node_queues.get(new_level, [])) and node_id in self.nodes:
                        logger.debug(f"Node {node_id} is not in queue, adding")
                        level_changes[node_id] = (self.node_levels[node_id], new_level)
                logger.debug(f"Current state - node_levels: {self.node_levels}")

            # Batch update queues after all level changes are known
            if level_changes:
                logger.debug(f"Level changes: {level_changes}")
                await self._update_queues(level_changes)
                logger.debug(f"Updated levels: {self.node_levels}")
                await self.send_graph_update()
            
        except Exception as e:
            logger.error(f"Error updating levels: {str(e)}")
            raise

    # async def _update_queues(self, level_changes):
    #     """Batch update queues based on level changes"""
    #     try:
    #         for node_id, (old_level, new_level) in level_changes.items():
    #             # Validate node exists
    #             if node_id not in self.nodes:
    #                 logger.warning(f"Attempted to update queue for non-existent node {node_id}")
    #                 continue
                    
    #             # Check if node is in old queue
    #             if old_level in self.node_queues:
    #                 # Only modify if levels are different
    #                 if old_level != new_level:
    #                     self.node_queues[old_level] = [
    #                         (p, t) for p, t in self.node_queues[old_level] if t != node_id
    #                     ]
    #                     if not self.node_queues[old_level]:
    #                         del self.node_queues[old_level]
    #                     else:
    #                         heapq.heapify(self.node_queues[old_level])
    #                     logger.debug(f"Node {node_id} moved from level {old_level} to {new_level}")
                    
    #             # Check for duplicates before pushing
    #             if not any(n == node_id for _, n in self.node_queues[new_level]):
    #                 heapq.heappush(self.node_queues[new_level], 
    #                             (-self.priority_map[self.nodes[node_id].task.priority], node_id))
    #                 logger.debug(f"Node {node_id} added to level {new_level}")
                    
    #     except Exception as e:
    #         logger.error(f"Error updating queues: {str(e)}")
    #         raise

    # async def _update_queues(self, level_changes):
    #     """Batch update queues based on level changes"""
    #     try:
    #         logger.debug(f"Updating queues with level changes: {level_changes}")
    #         # Pre-calculate priorities for all nodes in batch
    #         priorities = {
    #             node_id: -self.priority_map[self.nodes[node_id].task.priority]
    #             for node_id in level_changes.keys()
    #             if node_id in self.nodes
    #         }
            
    #         # Track queues that need heapify
    #         modified_queues = set()
            
    #         for node_id, (old_level, new_level) in level_changes.items():
    #             if node_id not in priorities:
    #                 continue
                    
    #             priority = priorities[node_id]
                
    #             # Handle queue modifications
    #             if old_level in self.node_queues and old_level != new_level:
    #                 self._remove_from_queue(
    #                     self.node_queues[old_level], 
    #                     node_id, 
    #                     old_level,
    #                     modified_queues
    #                 )
                    
    #             # Add to new queue if not present
    #             self._add_to_queue(
    #                 self.node_queues[new_level],
    #                 node_id,
    #                 priority,
    #                 new_level
    #             )
                
    #         # Batch heapify modified queues
    #         for level in modified_queues:
    #             if level in self.node_queues and len(self.node_queues[level]) > 1:
    #                 heapq.heapify(self.node_queues[level])
                    
    #     except Exception as e:
    #         logger.error(f"Error updating queues: {str(e)}")
    #         raise

    async def _update_queues(self, level_changes):
        """Batch update queues based on level changes"""
        try:
            logger.debug(f"Starting _update_queues with changes: {level_changes} for node level changes: {self.node_levels}")
            modified_queues = set()
            
            for node_id, (old_level, new_level) in level_changes.items():
                logger.debug(f"Processing node {node_id}: old_level={old_level}, new_level={new_level}")
                
                # Validate node exists
                if node_id not in self.nodes:
                    logger.debug(f"Node {node_id} not found in self.nodes")
                    continue
                    
                logger.debug(f"Current queues state: {dict(self.node_queues)}")
                priority = -self.priority_map[self.nodes[node_id].task.priority]
                logger.debug(f"Calculated priority for node {node_id}: {priority}")
                
                # Handle queue modifications
                if old_level in self.node_queues and old_level != new_level:
                    logger.debug(f"Attempting to remove node {node_id} from level {old_level}")
                    removed = self._remove_from_queue(
                        self.node_queues[old_level], 
                        node_id, 
                        old_level,
                        modified_queues
                    )
                    logger.debug(f"Remove operation result: {removed}")
                    
                    if removed and not self.node_queues[old_level]:
                        logger.debug(f"Deleting empty queue at level {old_level}")
                        del self.node_queues[old_level]
                
                self._remove_from_level(old_level, node_id)

                # Add to new queue
                logger.debug(f"Adding node {node_id} to level {new_level}")
                self._add_to_queue(
                    self.node_queues[new_level],
                    node_id,
                    priority,
                    new_level
                )
                logger.debug(f"Updated queues state: {dict(self.node_queues)}")
                self._add_to_level(new_level, node_id)


            # Batch heapify modified queues
            logger.debug(f"Modified queues requiring heapify: {modified_queues}")
            for level in modified_queues:
                if level in self.node_queues and len(self.node_queues[level]) > 1:
                    logger.debug(f"Heapifying queue at level {level}")
                    heapq.heapify(self.node_queues[level])
            
            logger.debug(f"Updated queues state: {dict(self.node_queues)}")
            logger.debug(f"Updated node_levels: {self.node_levels}")
        except Exception as e:
            logger.error(f"Error in _update_queues: {str(e)}")
            logger.error(f"Current state - level_changes: {level_changes}")
            logger.error(f"Current state - queues: {dict(self.node_queues)}")
            raise
    # def _remove_from_queue(self, queue, node_id, level, modified_queues):
    #     """Remove node from queue efficiently"""
    #     try:
    #         logger.debug(f"Removing node {node_id} from queue at level {level}")
    #         for idx, (_, n) in enumerate(queue):
    #             if n == node_id:
    #                 queue[idx] = queue[-1]
    #                 queue.pop()
    #                 modified_queues.add(level)
                    
    #                 if not queue:
    #                     del self.node_queues[level]
    #                     logger.debug(f"Removed empty queue at level {level}")
    #                 else:
    #                     logger.debug(f"Node {node_id} removed from level {level}")
    #                 break
    #     except Exception as e:
    #         logger.error(f"Error removing node {node_id} from queue at level {level}: {str(e)}")
    #         raise

    def _remove_from_level(self, level, node_id):
        """Remove node from level efficiently"""
        try:
            logger.debug(f"Removing node {node_id} from level {level}")
        
            # Check if node exists at this level
            if self.node_levels.get(node_id) != level:
                logger.debug(f"Node {node_id} not found at level {level}")
                # return False
            # Remove from node_levels
            self.node_levels.pop(node_id, None)
            logger.debug(f"Removed node {node_id} from node_levels at level {level}")
            logger.debug(f"Current node_levels: {self.node_levels}")
        except Exception as e:
            logger.error(f"Error removing node {node_id} from level {level}: {str(e)}")
            raise

    def _add_to_level(self, level, node_id):
        """Add node to level efficiently"""
        try:
            logger.debug(f"Adding node {node_id} to level {level}")
            if node_id not in self.node_levels: 
                self.node_levels[node_id] = level
            logger.debug(f"Added node {node_id} to node_levels at level {level}")
            logger.debug(f"Current node_levels: {self.node_levels}")
        except Exception as e:
            logger.error(f"Error adding node {node_id} to level {level}: {str(e)}")
            raise

    def _remove_from_queue(self, queue, node_id, level, modified_queues):
        """Remove node from queue efficiently"""
        try:
            logger.debug(f"Starting _remove_from_queue for node {node_id} at level {level}")
            logger.debug(f"Current queue at level {level}: {queue}")
            
            if not queue:
                logger.debug(f"Queue is empty at level {level}")
                return False
                
            # Find the index of the node
            node_index = None
            for i, (priority, n) in enumerate(queue):
                logger.debug(f"Checking queue item {i}: priority={priority}, node={n}")
                if n == node_id:
                    node_index = i
                    logger.debug(f"Found node {node_id} at index {i}")
                    break
                    
            if node_index is None:
                logger.debug(f"Node {node_id} not found in queue at level {level}")
                return False
                
            # Safe removal
            logger.debug(f"Queue length before removal: {len(queue)}")
            if node_index < len(queue):
                if node_index == len(queue) - 1:  # Last element
                    logger.debug(f"Removing last element at index {node_index}")
                    queue.pop()
                else:
                    logger.debug(f"Swapping element at index {node_index} with last element")
                    queue[node_index] = queue[-1]
                    queue.pop()
                    # Only sift if we swapped (not if we removed last element)
                    if len(queue) > 1:
                        logger.debug(f"Maintaining heap property for queue of length {len(queue)}")
                        heapq._siftup(queue, node_index)
                    
                modified_queues.add(level)
                logger.debug(f"Queue after removal: {queue}")
                return True
                
            logger.debug(f"Node index {node_index} out of range for queue length {len(queue)}")
            return False
            
        except Exception as e:
            logger.error(f"Error removing node {node_id} from queue at level {level}: {str(e)}")
            logger.error(f"Queue state at error: {queue}")
            logger.error(f"Node index at error: {node_index if 'node_index' in locals() else 'Not found'}")
            return False
    
    def _add_to_queue(self, queue, node_id, priority, level):
        """Add node to queue if not present"""
        try:
            logger.debug(f"Adding node {node_id} to queue at level {level}")
            if node_id in self.nodes and not self.nodes[node_id].state == NeuronNodeState.COMPLETED:
                if not any(n == node_id for _, n in queue):
                    if level not in self.node_queues:
                        self.node_queues[level] = []
                    heapq.heappush(queue, (priority, node_id))
                    logger.debug(f"Node {node_id} added to level {level}")
        except Exception as e:
            logger.error(f"Error adding node {node_id} to queue at level {level}: {str(e)}")
            raise
            
    async def handle_completed_task(self, node_id: str):
        try:
            logger.info(f"Handling completed task: {node_id}")
            self.nodes[node_id].state = NeuronNodeState.COMPLETED
            await self.update_levels(node_id)
            # Update dependencies and in-degree for all nodes
            dependent_nodes = self.node_edges[node_id]
            for dependent_node in dependent_nodes:
                logger.debug(f"Dependent node: {dependent_node}, for parent node: {node_id}")
                self.node_in_degree[dependent_node] -= 1
                logger.debug(f"Updated in-degree for node {dependent_node}: {self.node_in_degree[dependent_node]}")
                await self.update_levels(dependent_node)
            #     # If a node now has no dependencies, add it to the execution queue
            #     if self.node_in_degree[dependent_node] == 0:
            #         level = self.node_levels[dependent_node]
            #         priority = self.priority_map[self.nodes[dependent_node].task.priority]
            #         heapq.heappush(self.node_queues[level], (-priority, dependent_node))
            #         logger.debug(f"Added node {dependent_node} to execution queue at level {level}")
            # await self.send_graph_update()
            logger.info(f"Task {node_id} marked as completed and dependencies updated")
        except Exception as e:
            logger.error(f"Error handling completed task: {str(e)}")
            raise

    # async def execute_next_node(self):
    #     try:
    #         logger.debug(f"Executing next node from queue {self.node_queues}")
    #         for level in sorted(self.node_queues.keys()):
    #             # Keep track of nodes we've seen at this level
    #             if level not in self.node_queues:
    #                 logger.debug(f"Level {level} no longer exists, skipping")
    #                 continue
                
    #             seen_at_level = set()
    #             while self.node_queues[level]:
    #                 _, node_id = heapq.heappop(self.node_queues[level])
                    
    #                 # If we've already seen this node at this level, we have a cycle
    #                 if node_id in seen_at_level:
    #                     logger.error(f"Detected cycle with node {node_id} at level {level}")
    #                     # Skip this node instead of pushing it back
    #                     continue
                    
    #                 seen_at_level.add(node_id)
                    
    #                 # Verify node still exists
    #                 if node_id not in self.nodes:
    #                     logger.debug(f"Node {node_id} was deleted, skipping")
    #                     continue

    #                 node = self.nodes[node_id]
    #                 logger.debug(f"Considering node {node_id} in state {node.state} with in-degree {self.node_in_degree.get(node_id, 0)} from queue level {level}")
                    
    #                 # Log dependency information
    #                 dependencies = [dep for dep in self.node_edges.keys() if node_id in self.node_edges[dep]]
    #                 logger.debug(f"Node {node_id} depends on: {dependencies}")
    #                 logger.debug(f"Dependency states: {[(dep, self.nodes[dep].state if dep in self.nodes else 'NOT_FOUND') for dep in dependencies]}")
                    
    #                 if node.state == NeuronNodeState.COMPLETED:
    #                     continue
                        
    #                 elif node.state in [NeuronNodeState.PENDING, NeuronNodeState.FAILED]:
    #                     # Check if dependencies are met
    #                     if self.node_in_degree.get(node_id, 0) == 0:
    #                         try:
    #                             await self.execute_node(node_id)
    #                             await self.update_levels(node_id)
    #                             return True
    #                         except Exception as e:
    #                             logger.error(f"Error executing node {node_id}: {e}")
    #                             heapq.heappush(self.node_queues[level], 
    #                                          (-self.priority_map[node.task.priority], node_id))
    #                     else:
    #                         # Node has dependencies, update its level and push back
    #                         await self.update_levels(node_id)
    #                         if node_id in self.nodes:  # Recheck as update_levels might modify graph
    #                             heapq.heappush(self.node_queues[level], 
    #                                          (-self.priority_map[node.task.priority], node_id))
                

    #         if any(self.node_queues.values()):
    #             logger.warning("All remaining tasks have unmet dependencies")
    #             self.log_dependency_status()
    #         return False
    #     except Exception as e:
    #         logger.error(f"Error executing next node: {str(e)}")
    #         raise

    async def execute_next_node(self):
        try:
            logger.debug(f"Current queue state: {self.node_queues}")
            executed_any = False

            for level in sorted(self.node_queues.keys()):
                if level not in self.node_queues:
                    logger.debug(f"Level {level} no longer exists, skipping")
                    continue
                    
                level_modified = True
                while level_modified:  # Keep processing current level while it's being modified
                    level_modified = False
                    seen_at_level = set()
                    
                    while self.node_queues[level]:
                        logger.debug(f"node pop, {level}, {self.node_queues}")
                        _, node_id = heapq.heappop(self.node_queues[level])
                        logger.debug(f"node pop check, {level}, {self.node_queues}")

                        if node_id in seen_at_level:
                            logger.error(f"Detected cycle with node {node_id} at level {level}")
                            continue
                        seen_at_level.add(node_id)
                        
                        # Verify node still exists
                        if node_id not in self.nodes:
                            logger.debug(f"Node {node_id} was deleted, skipping")
                            continue
                            
                        node = self.nodes[node_id]
                        logger.debug(f"Considering node {node_id} in state {node.state} "
                                f"with in-degree {self.node_in_degree.get(node_id, 0)}")
                        
                        dependencies = [dep for dep in self.node_edges.keys() 
                                    if node_id in self.node_edges[dep]]
                        logger.debug(f"Node {node_id} depends on: {dependencies}")
                        
                        if node.state == NeuronNodeState.COMPLETED:
                            continue
                            
                        elif node.state in [NeuronNodeState.PENDING, NeuronNodeState.FAILED]:
                            if self.node_in_degree.get(node_id, 0) == 0:
                                try:
                                    await self.execute_node(node_id)
                                    # await self.update_levels(node_id)
                                    executed_any = True
                                    level_modified = True  # Mark that we need another pass at this level
                                    break  # Break to refresh queue state
                                except Exception as e:
                                    logger.error(f"Error executing node {node_id}: {e}")
                                    await self.update_levels(node_id)
                            # else:
                                # await self.update_levels(node_id)
                            
                # Clear empty queues
                if not self.node_queues[level]:
                    del self.node_queues[level]
                    
            return executed_any
            
        except Exception as e:
            logger.error(f"Error in execute_next_node: {str(e)}")
            raise

    def log_dependency_status(self):
        """Log detailed status of remaining dependencies"""
        for level, nodes in self.node_queues.items():
            for _, node_id in nodes:
                if node_id in self.nodes:
                    deps = [dep for dep in self.node_edges.keys() if node_id in self.node_edges[dep]]
                    dep_states = [(dep, self.nodes[dep].state if dep in self.nodes else 'NOT_FOUND') 
                                for dep in deps]
                    logger.debug(f"Node {node_id} at level {level} waiting on: {dep_states}")
                    
    async def execute_node(self, node_id: str):
        try:
            logger.info(f"Executing node: {node_id} in state: {self.nodes[node_id].state}")
            node = self.nodes[node_id]
            if node.state in [NeuronNodeState.PENDING, NeuronNodeState.FAILED]:
                success = await node.run()
                logger.debug(f"Task '{node.task.description}' completed with success: {success}")
                if success:
                    logger.info(f"Task '{node.task.description}' completed successfully.")
                    # await self.handle_completed_task(node_id)
                else:
                    logger.error(f"Task '{node.task.description}' failed.")
                    await self.delete_node(node_id)
            else:
                logger.warning(f"Task '{node.task.description}' is not in a valid state")
            await self.update_levels(node_id)
            await self.send_graph_update()
        except Exception as e:
            logger.error(f"Error executing node: {str(e)}")
            raise

    async def execute_nodes_concurrently(self):
        try:
            logger.info("Executing nodes concurrently")
            iteration_count = 0
            while await self.execute_next_node():
                iteration_count += 1
                if iteration_count % 10 == 0:  # Validate every 10 iterations
                    self.validate_graph_state()
            if any(self.node_queues.values()):
                logger.error("Unable to complete all tasks due to unmet dependencies")
        except Exception as e:
            logger.error(f"Error executing nodes concurrently: {str(e)}")
            raise

    # async def delete_node(self, node_id: str):
    #     try:
    #         logger.info(f"Attempting to delete node: {node_id}")
            
    #         # Check if the node exists
    #         if node_id not in self.nodes:
    #             logger.warning(f"Node {node_id} not found in self.nodes")
    #             return

    #         # Log the type and content of the node
    #         node = self.nodes[node_id]
    #         logger.debug(f"Node type: {type(node)}, content: {node}")

    #         # Update dependencies and in-degree for all nodes
    #         dependent_nodes = list(self.node_edges[node_id])

    #         # Remove the node from self.nodes
    #         del self.nodes[node_id]
    #         logger.debug(f"Node removed from self.nodes")

    #         # Remove the node from node_edges
    #         if node_id in self.node_edges:
    #             del self.node_edges[node_id]
    #         logger.debug(f"Node removed from node_edges")

    #         # Remove the node from node_in_degree
    #         if node_id in self.node_in_degree:
    #             del self.node_in_degree[node_id]
    #         logger.debug(f"Node removed from node_in_degree")

    #         # Remove the node from node_levels
    #         if node_id in self.node_levels:
    #             del self.node_levels[node_id]
    #         logger.debug(f"Node removed from node_levels")

    #         # Remove the node from priority queues
    #         for level, queue in self.node_queues.items():
    #             logger.debug(f"Checking queue at level {level}")
    #             new_queue = []
    #             for item in queue:
    #                 if isinstance(item, tuple) and len(item) == 2:
    #                     priority, queue_node_id = item
    #                     if queue_node_id != node_id:
    #                         new_queue.append(item)
    #                 else:
    #                     logger.warning(f"Unexpected item in queue: {item}")
    #             self.node_queues[level] = new_queue
    #             logger.debug(f"Queue at level {level} updated")

    #         logger.debug(f"Updating in-degree and levels for dependent nodes: {dependent_nodes}")
    #         for dependent_node in dependent_nodes:
    #             logger.debug(f"Dependent node: {dependent_node}, for parent node: {node_id}")
    #             self.node_in_degree[dependent_node] -= 1
    #             logger.debug(f"Updated in-degree for node {dependent_node}: {self.node_in_degree[dependent_node]}")
    #             await self.update_levels(dependent_node)

    #         logger.info(f"Node {node_id} successfully deleted")
    #     except Exception as e:
    #         logger.error(f"Error deleting node {node_id}: {str(e)}")
    #         logger.exception("Traceback:")
    #         raise

    def _build_queue_index(self):
        """Build index for O(1) node lookup in queues."""
        try:
            self._queue_index.clear()
            for level, queue in self.node_queues.items():
                for idx, (_, node_id) in enumerate(queue):
                    self._queue_index[level][node_id] = idx
        except Exception as e:  
            logger.error(f"Error building queue index: {str(e)}")
            raise
    def _remove_from_queue_indexed(self, queue, node_id, level):
        """O(1) node removal using index."""
        try:
            if level in self._queue_index and node_id in self._queue_index[level]:
                idx = self._queue_index[level][node_id]
                if idx < len(queue):
                    queue[idx] = queue[-1]
                    queue.pop()
                    del self._queue_index[level][node_id]
                    if queue:
                        heapq._siftup(queue, idx)
                    return True
            return False
        except Exception as e:
            logger.error(f"Error removing node {node_id} from queue index: {str(e)}")
            raise
    # async def delete_node(self, node_id: str):

    #     """Delete a node and update all related data structures."""
    #     try:
    #         logger.info(f"Attempting to delete node: {node_id}")
            
    #         # Check if node exists
    #         if node_id not in self.nodes:
    #             logger.warning(f"Node {node_id} not found in self.nodes")
    #             return

    #         # Cache node and its dependents before deletion
    #         node = self.nodes[node_id]
    #         dependent_nodes = list(self.node_edges.get(node_id, set()))
    #         logger.debug(f"Node type: {type(node)}, dependents: {dependent_nodes}")

    #         # Batch remove node from all data structures
    #         self._remove_node_from_structures(node_id)
            
    #         # Remove node from queues efficiently
    #         self._remove_node_from_queues(node_id)
            
    #         # Update dependent nodes
    #         await self._update_dependent_nodes(dependent_nodes, node_id)
            
    #         logger.info(f"Node {node_id} successfully deleted")
            
    #     except Exception as e:
    #         logger.error(f"Error deleting node {node_id}: {str(e)}")
    #         logger.exception("Traceback:")
    #         raise


    # async def delete_node(self, node_id: str):

    #     """Delete a node and update all related data structures."""
    #     try:
    #         logger.info(f"Attempting to delete node: {node_id}")
            
    #         # 1. Check if node exists and get initial state
    #         if node_id not in self.nodes:
    #             logger.warning(f"Node {node_id} not found in self.nodes")
    #             return
                
    #         # 2. Cache all necessary information before any modifications
    #         current_level = self.node_levels.get(node_id)
    #         dependent_nodes = list(self.node_edges.get(node_id, set()))
    #         incoming_edges = [parent for parent, children in self.node_edges.items() 
    #                         if node_id in children]
    #         logger.debug(f"Node {node_id} at level {current_level} with dependents: {dependent_nodes}")
    #         logger.debug(f"Incoming edges from: {incoming_edges}")
            
    #         # 3. Remove incoming edges first (prevent dangling references)
    #         for parent_id in incoming_edges:
    #             self.node_edges[parent_id].discard(node_id)
    #             self.node_in_degree[node_id] -= 1
    #         logger.debug("Removed incoming edges")
            
    #         # 4. Remove from queue at current level (maintain heap integrity)
    #         self._remove_node_from_queues(node_id)

    #         # 5. Remove from queue at current level (maintain heap integrity)
    #         if current_level is not None:
    #             self._remove_from_level(current_level, node_id)
    #         logger.debug("Removed from level queue")
            
    #         # 6. Remove outgoing edges and update dependents' in-degree
    #         for dependent_id in dependent_nodes:
    #             self.node_in_degree[dependent_id] -= 1
    #         self.node_edges.pop(node_id, None)
    #         logger.debug("Removed outgoing edges")
            
    #         # 7. Clean up remaining data structures
    #         self.nodes.pop(node_id, None)
    #         self.node_levels.pop(node_id, None)
    #         self.node_in_degree.pop(node_id, None)
    #         logger.debug("Cleaned up remaining data structures")
            
    #         # 8. Update dependent nodes' levels (might need requeuing)
    #         for dependent_id in dependent_nodes:
    #             if dependent_id in self.nodes:  # Check if still exists
    #                 await self.update_levels(dependent_id)
    #         logger.debug("Updated dependent nodes")
            
    #         logger.info(f"Node {node_id} successfully deleted")
            
    #         logger.debug(f"Current state - Nodes: {list(self.nodes.keys())}")
    #         logger.debug(f"Current state - Queues: {dict(self.node_queues)}")
    #         logger.debug(f"Current state - Levels: {dict(self.node_levels)}")
    #         logger.debug(f"Current state - In-degree: {dict(self.node_in_degree)}")
    #         logger.debug(f"Current state - Edges: {dict(self.node_edges)}")
    #     except Exception as e:
    #         logger.error(f"Error deleting node {node_id}: {str(e)}")
    #         logger.error(f"Current state - Nodes: {list(self.nodes.keys())}")
    #         logger.error(f"Current state - Queues: {dict(self.node_queues)}")
    #         raise


    def _validate_node_exists(self, node_id: str) -> bool:
        """Validate node exists in graph."""
        try:
            logger.debug(f"Validating node {node_id}")
            if node_id not in self.nodes:
                logger.warning(f"Node {node_id} not found in self.nodes")
                return False
            return True
        except Exception as e:
            logger.error(f"Error validating node {node_id}: {str(e)}")
            raise

    def _remove_incoming_edges(self, node_id: str):
        """Remove all incoming edges to node."""
        try:
            logger.debug(f"Removing incoming edges for node {node_id}")
            incoming_edges = [parent for parent, children in self.node_edges.items() if node_id in children]
            for parent_id in incoming_edges:
                self.node_edges[parent_id].discard(node_id)
                self.node_in_degree[node_id] -= 1
        except Exception as e:
            logger.error(f"Error removing incoming edges for node {node_id}: {str(e)}")
            raise

    def _remove_outgoing_edges(self, node_id: str):
        """Remove all outgoing edges from node."""
        try:
            logger.debug(f"Removing outgoing edges for node {node_id}")
            dependent_nodes = self.node_edges[node_id]
            for dependent_id in dependent_nodes:
                self.node_in_degree[dependent_id] -= 1
            self.node_edges.pop(node_id, None)
        except Exception as e:
            logger.error(f"Error removing outgoing edges for node {node_id}: {str(e)}")
            raise

    def _cleanup_node_data(self, node_id: str):
        """Remove node from all data structures."""
        try:
            logger.debug(f"Cleaning up node data for node {node_id}")
            self.nodes.pop(node_id, None)
            self.node_edges.pop(node_id, None)
            self.node_in_degree.pop(node_id, None)
        except Exception as e:  
            logger.error(f"Error cleaning up node data for node {node_id}: {str(e)}")
            raise

    async def _update_dependent_levels(self, dependent_nodes: list[str]):
        """Update levels of all dependent nodes."""
        for dependent_id in dependent_nodes:
            if dependent_id in self.nodes:
                await self.update_levels(dependent_id)

    def _log_graph_state(self):
        """Log current state of the graph."""
        logger.debug(f"Current state - Nodes: {list(self.nodes.keys())}")
        logger.debug(f"Current state - Queues: {dict(self.node_queues)}")
        logger.debug(f"Current state - Levels: {dict(self.node_levels)}")
        logger.debug(f"Current state - In-degree: {dict(self.node_in_degree)}")
        logger.debug(f"Current state - Edges: {dict(self.node_edges)}")

    async def delete_node(self, node_id: str):

        """Delete a node and update all related data structures."""
        try:
            logger.info(f"Attempting to delete node: {node_id}")
            
            # 1. Check if node exists and get initial state
            if not self._validate_node_exists(node_id):
                return
                
            # 2. Cache all necessary information before any modifications
            current_level = self.node_levels.get(node_id)
            dependent_nodes = list(self.node_edges.get(node_id, set()))
            incoming_edges = [parent for parent, children in self.node_edges.items() 
                            if node_id in children]
            logger.debug(f"Node {node_id} at level {current_level} with dependents: {dependent_nodes}")
            logger.debug(f"Incoming edges from: {incoming_edges}")
            
            # 3. Remove incoming edges first (prevent dangling references)
            self._remove_incoming_edges(node_id)
            logger.debug("Removed incoming edges")
            
            # 4. Remove from queue at current level (maintain heap integrity)
            self._remove_node_from_queues(node_id)
            if current_level is not None:
                self._remove_from_level(current_level, node_id)
            logger.debug("Removed from level queue")
            
            # 5. Remove outgoing edges and update dependents' in-degree
            self._remove_outgoing_edges(node_id)
            logger.debug("Removed outgoing edges")
            
            # 7. Clean up remaining data structures
            self._cleanup_node_data(node_id)
            logger.debug("Cleaned up remaining data structures")
            
            # 8. Update dependent nodes' levels (might need requeuing)
            await self._update_dependent_levels(dependent_nodes)
            logger.debug("Updated dependent nodes")
            
            logger.info(f"Node {node_id} successfully deleted")
            self._log_graph_state()

        except Exception as e:
            logger.error(f"Error deleting node {node_id}: {str(e)}")
            logger.error(f"Current state - Nodes: {list(self.nodes.keys())}")
            logger.error(f"Current state - Queues: {dict(self.node_queues)}")
            raise


    def _remove_node_from_structures(self, node_id: str):
        """Remove node from all graph data structures."""
        try:
            logger.debug(f"Removing node {node_id} from all data structures")
            # Use dict.pop() with default value to handle missing keys
            self.nodes.pop(node_id, None)
            self.node_edges.pop(node_id, None)
            self.node_in_degree.pop(node_id, None)
            self.node_levels.pop(node_id, None)
            logger.debug(f"Node {node_id} removed from all data structures")
        except Exception as e:
            logger.error(f"Error removing node {node_id} from all data structures: {str(e)}")
            raise

    # def _remove_node_from_queues(self, node_id: str):
    #     """Remove node from priority queues efficiently."""
    #     try:
    #         logger.debug(f"Removing node {node_id} from queues")
    #         modified_levels = set()
    #         try:
    #             for level, queue in self.node_queues.items():
    #                 # Use our existing helper method
    #                 if any(n == node_id for _, n in queue):
    #                     self._remove_from_queue(queue, node_id, level, modified_levels)
    #                     # modified_levels.append(level)
    #         except Exception as e:
    #             logger.error(f"Error removing node {node_id} from queues: {str(e)}")
    #             raise
    #         # Clean up empty queues
    #         logger.debug(f"Modified levels: {modified_levels}")
    #         try:
    #             for level in modified_levels:
    #                 if level in self.node_queues and not self.node_queues[level]:
    #                     del self.node_queues[level]
    #                     logger.debug(f"Removed empty queue at level {level}")
    #         except Exception as e:
    #             logger.error(f"Error removing node {node_id} from queues: {str(e)}")
    #             raise
    #     except Exception as e:
    #         logger.error(f"Error removing node {node_id} from queues: {str(e)}")
    #         raise

    def _remove_node_from_queues(self, node_id: str):
        """Remove node from priority queues with minimal memory usage."""
        try:
            # Store levels in a set for O(1) lookup
            levels_to_clean = set()
            
            # Use tuple for safe iteration
            for level in tuple(self.node_queues.keys()):
                try:
                    if level in self.node_queues:
                        self._remove_from_queue(
                            self.node_queues[level], 
                            node_id, 
                            level, 
                            levels_to_clean
                        )
                except Exception as e:
                    # Use error instead of exception for logger
                    logger.error(f"Error processing level {level}: {str(e)}")
                    continue  # Continue with other levels even if one fails
            logger.debug(f"Removed node {node_id} from queues")
            logger.debug(f"Levels to clean: {levels_to_clean}")
            # Clean up empty queues
            for level in levels_to_clean:
                try:
                    if level in self.node_queues and not self.node_queues[level]:
                        del self.node_queues[level]
                except Exception as e:
                    logger.error(f"Error cleaning up level {level}: {str(e)}")
                    
        except Exception as e:
            # Use error instead of exception
            logger.error(f"Error removing node {node_id} from queues: {str(e)}")
            raise
        
    async def _update_dependent_nodes(self, parent_node_id: str):
        """Update in-degree and levels for dependent nodes."""
        try:
            logger.debug(f"Updating in-degree and levels for dependent nodes: {dependent_nodes}")
            dependent_nodes = self.node_edges[parent_node_id]
            for dependent_node in dependent_nodes:
                if dependent_node in self.node_in_degree:
                    self.node_in_degree[dependent_node] -= 1
                    logger.debug(f"Updated in-degree for node {dependent_node}: "
                                f"{self.node_in_degree[dependent_node]}")
                    await self.update_levels(dependent_node)
        except Exception as e:
            logger.error(f"Error updating in-degree and levels for dependent nodes: {str(e)}")
            raise

    async def run(self):
        try:
            logger.info("Starting graph execution")
            # if not self.root:
            #     raise ValueError("Root node not set")
            # await self.root.run()
            await self.execute_nodes_concurrently()
        except Exception as e:
            logger.error(f"Error running graph: {str(e)}")
            raise

class NeuronNode:
    def __init__(self, task: AtomicTask, graph: NeuronGraph):
        logger.info(f"Initializing NeuronNode with task: {task.id}")
        self.graph = graph
        self.id = task.id
        self.task = task
        self.state: NeuronNodeState = NeuronNodeState.PENDING
        self.success_count = 0
        self.failure_count = 0
        self.valid_transitions = {
            NeuronNodeState.PENDING: [NeuronNodeState.IN_PROGRESS, NeuronNodeState.FAILED],
            NeuronNodeState.IN_PROGRESS: [NeuronNodeState.COMPLETED, NeuronNodeState.FAILED],
            NeuronNodeState.COMPLETED: [],
            NeuronNodeState.FAILED: [NeuronNodeState.PENDING],
        }
        self.tool_manager = ToolManager()

    def set_state(self, new_state: NeuronNodeState):
        try:
            logger.debug(f"Setting node: {self.id} state from {self.state} to {new_state}")
            if new_state in self.valid_transitions[self.state]:
                self.state = new_state
                logger.debug(f"Node: {self.id} state set to {self.state}")
            else:
                raise ValueError(f"Invalid transition for node: {self.id} from {self.state} to {new_state}")
        except Exception as e:
            logger.error(f"Error setting node: {self.id} state: {str(e)}")
            raise

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def create_subtasks(self):
        logger.info(f"Creating subtasks for task: {self.task.id}")
        try:
            prompt = plan_prompt(self.task.__dict__)
            try:
                tasks_response = await self.call_llm(prompt)
                logger.debug(f"Planner LLM subtasks response: {tasks_response}")
            except Exception as e:
                logger.error(f"Error calling LLM: {str(e)}")
                raise

            tasks = tasks_response['plan'] if isinstance(tasks_response, dict) and 'plan' in tasks_response else tasks_response
            parent_id = self.id
            try:
                grandparent_ids = [node_id for node_id, children in self.graph.node_edges.items() if parent_id in children]
                logger.debug(f"grandparent_ids: {grandparent_ids}")
            except Exception as e:
                logger.error(f"Error getting grandparent IDs: {str(e)}")
                raise

            if not isinstance(tasks, list):
                raise ValueError("LLM response is not a list of tasks")
            
            if len(tasks) <= 1:
                logger.info(f"Only one or no subtasks returned for task {self.task.id}. Skipping subtask creation.")
                return False
            
            try:
                id_mapping = {task['task_id']: self.graph.get_next_task_id() for task in tasks}
            except Exception as e:
                logger.error(f"Error creating ID mapping: {str(e)}")
                raise

            task_with_out_edges = set()
            all_task_ids = set()

            for task in tasks:
                try:
                    if not all(key in task for key in ['task_id', 'description', 'estimated_duration']):
                        logger.warning(f"Skipping invalid task: {task}")
                        continue
                    
                    new_task_id = id_mapping[task['task_id']]
                    dependencies = [id_mapping.get(dep, dep) for dep in task.get('dependencies', [])]
                    # if not dependencies and parent_id and parent_id not in dependencies and new_task_id != parent_id:
                    #     dependencies = [parent_id]
                    #     logger.debug(f"dependencies: {dependencies}")

                    atomic_task = AtomicTask(
                        id=new_task_id,
                        description=task['description'],
                        estimated_time=timedelta(minutes=int(task['estimated_duration'])),
                        actions=task.get('actions', []),
                        type=MessageType.TASK.value,
                        status=Status.PENDING,
                        priority=Priority.MEDIUM,
                        data={'dependencies': dependencies}
                    )
                    node = NeuronNode(atomic_task, self.graph)
                    logger.debug(f"Created atomic task: {atomic_task}")
                    await self.graph.add_node(node)
                    logger.debug(f"Added atomic task to graph: {self.graph.nodes}")
                    
                    all_task_ids.add(new_task_id)
                    logger.debug(f"adding dependencies to new task {new_task_id}")
                    
                    logger.debug(f"adding dependencies to node {new_task_id} from grandparent nodes {grandparent_ids}")
                    for grandparent_id in grandparent_ids:
                        try:
                            if not dependencies:
                                await self.graph.add_dependency(grandparent_id, new_task_id)
                                logger.debug(f"added dependency from {grandparent_id} to {new_task_id}")
                            await self.graph.remove_dependency(grandparent_id, parent_id)
                            logger.debug(f"removed dependency from {grandparent_id} to {parent_id}")
                        except Exception as e:
                            logger.error(f"Error managing dependencies for grandparent {grandparent_id}: {str(e)}")
                    

                    for dep_id in dependencies:
                        task_with_out_edges.add(dep_id)
                        try:
                            if dep_id in self.graph.nodes:
                                await self.graph.add_dependency(dep_id, new_task_id)
                            else:
                                logger.warning(f"Dependency {dep_id} not found in graph for task {new_task_id}")
                        except Exception as e:
                            logger.error(f"Error adding dependency {dep_id} -> {new_task_id}: {str(e)}")
                    

                    logger.debug(f"added dependencies to node {new_task_id} from grandparent nodes {grandparent_ids}")
                except Exception as e:
                    logger.error(f"Error processing task {task.get('task_id', 'unknown')}: {str(e)}")

            try:
                tasks_without_out_edges = all_task_ids - task_with_out_edges
                logger.debug(f"tasks_without_out_edges: {tasks_without_out_edges}")
                child_ids = list(self.graph.node_edges.get(parent_id, []))
                logger.debug(f"child_ids: {child_ids}")
                try:
                    for task_id in tasks_without_out_edges:
                        for child_id in child_ids:
                            await self.graph.add_dependency(task_id, child_id)
                            logger.debug(f"added dependency from {task_id} to {child_id}")
                            await self.graph.remove_dependency(parent_id, child_id)
                            logger.debug(f"removed dependencies from {parent_id} to {child_id}")
                except Exception as e:
                    logger.error(f"Error managing dependencies for task without out edges {task_id}: {str(e)}")
            except Exception as e:
                logger.error(f"Error processing tasks without out edges: {str(e)}")

            try:
                logger.debug(f"deleting node after subtasks created for {parent_id}")
                await self.delete_node()
                logger.debug(f"deleted node {parent_id}")
            except Exception as e:
                logger.error(f"Error deleting parent node {parent_id}: {str(e)}")

            logger.debug(f"Added dependencies to graph: {self.graph.node_edges}")
            return True
        except Exception as e:
            logger.error(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
            await self.handle_subtask_creation_error(e)
            raise

    async def handle_subtask_creation_error(self, e):
        try:
            logger.error(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
            if isinstance(e, RecursionError):
                logger.error(f"Cycle detected while adding dependencies for task '{self.task.description}'")
                for dep_id in self.graph.node_edges[self.id]:
                    await self.graph.remove_dependency(self.id, dep_id)
                raise RecursionError(f"Cycle detected while adding dependencies for task '{self.task.description}'")
            else:
                raise ValueError(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
        except Exception as e:
            logger.error(f"Error handling subtask creation error: {str(e)}")
            raise

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def run_task(self):
        logger.debug(f"Running task: {self.task.id}")
        try:
            # Implement task execution logic here
            # For example, fetching video content, summarizing, etc.
            if self.task.actions:
                logger.info(f"Executing task: {self.task.id} - {self.task.description}")
                # tool_name = task.tool
                # tool_params = task.params
                for action in self.task.actions:
                    logger.info(f"Executing action: {action}")
                    # result = await self.tool_manager.execute_action(action)
                    # logger.info(f"Action result: {result}")
                    # logger.debug(f"Task result: {result}")
                return True
            else:
                logger.info(f"No actions to execute for task: {self.task.id} - {self.task.description}")
                return True
        except Exception as e:
            logger.error(f"Error executing task: {str(e)}")
            return False

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def run(self):
        logger.info(f"Running node: {self.task.id}")
        self.set_state(NeuronNodeState.IN_PROGRESS)

        try:
            subtask_created = await self.should_create_subtasks()
            if subtask_created:
                logger.info(f"Subtasks created for task: {self.task.id} - {self.task.description}")
                return True
            else:
                await self.execute_task()
                return self.state == NeuronNodeState.COMPLETED
        except Exception as e:
            await self.handle_run_error(e)

    async def should_create_subtasks(self):
        try:
            return await self.create_subtasks()
        except Exception as e:
            logger.error(f"Error in subtask creation for '{self.task.description}': {str(e)}")
            await self.handle_subtask_creation_error(e)
            raise

    async def execute_task(self):
        try:
            success = await self.run_task()
            if success:
                await self.handle_task_success()
            else:
                await self.handle_task_failure()
        except Exception as e:
            logger.error(f"Error executing task '{self.task.description}': {str(e)}")
            await self.handle_task_execution_error(e)
            raise

    async def handle_task_success(self):
        logger.info(f"Task '{self.task.description}' completed successfully.")
        self.set_state(NeuronNodeState.COMPLETED)
        await self.graph.handle_completed_task(self.id)
        self.success_count += 1

    async def handle_task_failure(self):
        logger.error(f"Task '{self.task.description}' failed.")
        self.set_state(NeuronNodeState.FAILED)
        self.failure_count += 1
        await self.handle_failure()

    async def handle_run_error(self, error):
        logger.error(f"Error running task '{self.task.description}': {str(error)}")
        self.set_state(NeuronNodeState.FAILED)
        await self.handle_failure()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def call_llm(self, prompt):
        logger.debug(f"Calling LLM with prompt: {prompt}")
        try:
            return await planner_llm(prompt)
        except Exception as e:
            logger.error(f"LLM call failed: {str(e)}")
            raise

    async def handle_failure(self):
        logger.warning(f"Handling failure for task: {self.task.id}")
        try:
            prompt = f"Task '{self.task.description}' failed. Should I retry, delete, or create new subtasks?"
            decision = await self.call_llm(prompt)
            if "retry" in decision:
                logger.info(f"Retrying task: {self.task.id}")
                self.set_state(NeuronNodeState.PENDING)
                await self.run()
            elif "delete" in decision:
                logger.info(f"Deleting task: {self.task.id}")
                await self.delete_node()
            elif "create new subtasks" in decision:
                logger.info(f"Creating new subtasks for: {self.task.id}")
                await self.create_subtasks()
            await self.graph.send_graph_update()
        except Exception as e:
            logger.error(f"Failed to handle failure for task '{self.task.description}': {str(e)}")
            if isinstance(e, RecursionError):
                logger.error(f"Cycle detected while adding dependencies for task '{self.task.description}'")
                await self.create_subtasks()
            else:
                self.set_state(NeuronNodeState.FAILED)
                raise

    async def delete_node(self):
        try:
            logger.info(f"Deleting node: {self.task.id}")
            await self.graph.delete_node(self.id)
        except Exception as e:
            logger.error(f"Error deleting node '{self.task.description}': {str(e)}")
            raise

class NeuronModule:
    def __init__(self, graph_ws_server: GraphWebSocketServer):
        logger.info("Initializing NeuronModule")
        self.neuron_graph = NeuronGraph(graph_ws_server)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def plan(self, atomic_task: AtomicTask):
        logger.info(f"Planning for description: {atomic_task.description}")
        try:
            root_node = NeuronNode(atomic_task, self.neuron_graph)
            await self.neuron_graph.add_node(root_node)
            # self.neuron_graph.set_root(root_node)
            await self.neuron_graph.run()
        except Exception as e:
            logger.error(f"Error planning and executing tasks: {str(e)}")
            raise

import http.server
import socketserver
import threading
import webbrowser

class NeuronAgent:
    def __init__(self):
        logger.info("Initializing NeuronAgent")
        self.graph_ws_server = GraphWebSocketServer()
        self.neuron_module = NeuronModule(self.graph_ws_server)
        self.ws_server_task = None

    class CORSRequestHandler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header('Access-Control-Allow-Origin', '*')
            super().end_headers()

    @staticmethod
    def start_http_server():
        PORT = 8000
        Handler = NeuronAgent.CORSRequestHandler
        with socketserver.TCPServer(("", PORT), Handler) as httpd:
            print(f"Serving at port {PORT}")
            httpd.serve_forever()

    async def start_servers(self):
        self.ws_server_task = asyncio.create_task(self.graph_ws_server.run_server())
        await asyncio.sleep(2)  # Give the server a moment to start
        logger.info("WebSocket server start task created and awaited")
        
        # Start HTTP server in a separate thread
        self.http_server_thread = threading.Thread(target=self.start_http_server, daemon=True)
        self.http_server_thread.start()
        logger.info("HTTP server thread started")
        
        # Wait a moment for both servers to be ready
        await asyncio.sleep(1)
        
        # Open the visualization in the default web browser
        webbrowser.open('http://localhost:8000/templates/graph_visualizer.html')
        logger.info("Opened graph visualizer in web browser")

    async def stop_servers(self):
        if self.ws_server_task:
            self.ws_server_task.cancel()
            await self.ws_server_task
        logger.info("Servers stopped")

    async def wait_for_client(self):
        while not self.graph_ws_server.clients:
            await asyncio.sleep(0.1)
        logger.info("Client connected, starting task execution")

    async def plan_and_execute(self, atomic_task: AtomicTask):
        try:
            logger.info(f"Planning and executing for description: {atomic_task.description}")

            await self.start_servers()
            await self.wait_for_client()
            await self.neuron_module.plan(atomic_task)
        except Exception as e:
            logger.error(f"Error planning and executing tasks: {str(e)}")
            raise
        finally:
            await self.stop_servers()

# from integration.prompt_engine import plan_prompt, planner_llm
# from tenacity import retry, stop_after_attempt, wait_exponential
# from enum import Enum, auto
# from collections import defaultdict
# import asyncio
# import heapq
# from utils.logger import logger
# from typing import Dict, Any, Optional, Set, List
# from enum import Enum
# from datetime import datetime, timedelta
# import websockets
# import json
# from integration.websocket_server import GraphWebSocketServer
# from tools.tool_manager import ToolManager

# from integration.data_models import Priority, AtomicTask, MessageType, Status

# class NeuronNodeState(Enum):
#     IN_PROGRESS = "IN_PROGRESS"
#     PENDING = "PENDING"
#     COMPLETED = "COMPLETED"
#     FAILED = "FAILED"

# class NeuronGraph:
#     def __init__(self, graph_ws_server: GraphWebSocketServer):
#         logger.info("Initializing NeuronGraph")
#         # self.root = None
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
#             await self.update_levels(node.id)
#             # self.node_queues[self.priority_map[node.task.priority]].append(node)
#             # heapq.heappush(self.node_queues[self.node_levels[node.id]], (-self.priority_map[node.task.priority], node.id))

#             logger.debug(f"Node {node.id} added with priority {node.task.priority}")
#             await self.send_graph_update()
#             return node
#         except Exception as e:
#             logger.error(f"Error adding node: {str(e)}")
#             raise

#     # def set_root(self, node):
#     #     try:
#     #         logger.info(f"Setting root node: {node.id}")
#     #         self.root = node
#     #     except Exception as e:
#     #         logger.error(f"Error setting root node: {str(e)}")
#     #         raise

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
#             await self.update_levels(dependent_node_id)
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

#     async def remove_dependency(self, dependency_node_id: str, dependent_node_id: str):
#         try:
#             logger.info(f"Removing dependency: {dependency_node_id} -> {dependent_node_id}")
#             self.node_edges[dependency_node_id].remove(dependent_node_id)
#             self.node_in_degree[dependent_node_id] -= 1
#             logger.debug(f"Dependency removed successfully: {dependency_node_id} -> {dependent_node_id}")
#             await self.update_levels(dependent_node_id)
#         except KeyError:
#             logger.warning(f"Dependency {dependency_node_id} -> {dependent_node_id} not found")
#         except Exception as e:
#             logger.error(f"Error removing dependency: {str(e)}")
#             raise

#     async def update_levels(self, start_node_id):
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
#                 logger.debug(f"Dependencies for node {node_id}: {dependencies}")
#                 max_dep_level = max([self.node_levels.get(dep, -1) for dep in dependencies] + [-1])
#                 new_level = max_dep_level + 1
                
#                 if new_level != self.node_levels[node_id]:
#                     logger.debug(f"Updating level for node {node_id} from {self.node_levels[node_id]} to {new_level}")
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
            
#             # # Remove the completed task from its level queue
#             # level = self.node_levels[node_id]
#             # self.node_queues[level] = [item for item in self.node_queues[level] if item[1] != node_id]
#             # heapq.heapify(self.node_queues[level])
            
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
#             logger.debug(f"Executing next node from queue {self.node_queues}")
#             for level in sorted(self.node_queues.keys()):
#                 while self.node_queues[level]:
#                     _, node_id = heapq.heappop(self.node_queues[level])
#                     if node_id in self.nodes:
#                         node = self.nodes[node_id]
#                         logger.debug(f"Considering node {node_id} in state {node.state} with in-degree {self.node_in_degree.get(node_id, 0)} from queue level {level}")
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
#             node = self.nodes[node_id]
#             if node.state in [NeuronNodeState.PENDING, NeuronNodeState.FAILED]:
#                 success = await node.run()
#                 logger.debug(f"Task '{node.task.description}' completed with success: {success}")
#                 if success:
#                     logger.info(f"Task '{node.task.description}' completed successfully.")
#                     # await self.handle_completed_task(node_id)
#                 else:
#                     logger.error(f"Task '{node.task.description}' failed.")
#                     await self.delete_node(node_id)
#             else:
#                 logger.warning(f"Task '{node.task.description}' is not in a valid state")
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

#     async def delete_node(self, node_id: str):
#         try:
#             logger.info(f"Attempting to delete node: {node_id}")
            
#             # Check if the node exists
#             if node_id not in self.nodes:
#                 logger.warning(f"Node {node_id} not found in self.nodes")
#                 return

#             # Log the type and content of the node
#             node = self.nodes[node_id]
#             logger.debug(f"Node type: {type(node)}, content: {node}")

#             # Remove the node from self.nodes
#             del self.nodes[node_id]
#             logger.debug(f"Node removed from self.nodes")

#             # Remove the node from node_edges
#             if node_id in self.node_edges:
#                 del self.node_edges[node_id]
#             logger.debug(f"Node removed from node_edges")

#             # Remove the node from node_in_degree
#             if node_id in self.node_in_degree:
#                 del self.node_in_degree[node_id]
#             logger.debug(f"Node removed from node_in_degree")

#             # Remove the node from node_levels
#             if node_id in self.node_levels:
#                 del self.node_levels[node_id]
#             logger.debug(f"Node removed from node_levels")

#             # Remove the node from priority queues
#             for level, queue in self.node_queues.items():
#                 logger.debug(f"Checking queue at level {level}")
#                 new_queue = []
#                 for item in queue:
#                     if isinstance(item, tuple) and len(item) == 2:
#                         priority, queue_node_id = item
#                         if queue_node_id != node_id:
#                             new_queue.append(item)
#                     else:
#                         logger.warning(f"Unexpected item in queue: {item}")
#                 self.node_queues[level] = new_queue
#                 logger.debug(f"Queue at level {level} updated")

#             logger.info(f"Node {node_id} successfully deleted")
#         except Exception as e:
#             logger.error(f"Error deleting node {node_id}: {str(e)}")
#             logger.exception("Traceback:")
#             raise

#     async def run(self):
#         try:
#             logger.info("Starting graph execution")
#             # if not self.root:
#             #     raise ValueError("Root node not set")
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
#             try:
#                 tasks_response = await self.call_llm(prompt)
#                 logger.debug(f"Planner LLM subtasks response: {tasks_response}")
#             except Exception as e:
#                 logger.error(f"Error calling LLM: {str(e)}")
#                 raise

#             tasks = tasks_response['plan'] if isinstance(tasks_response, dict) and 'plan' in tasks_response else tasks_response
#             parent_id = self.id
#             try:
#                 grandparent_ids = [node_id for node_id, children in self.graph.node_edges.items() if parent_id in children]
#                 logger.debug(f"grandparent_ids: {grandparent_ids}")
#             except Exception as e:
#                 logger.error(f"Error getting grandparent IDs: {str(e)}")
#                 raise

#             if not isinstance(tasks, list):
#                 raise ValueError("LLM response is not a list of tasks")
            
#             if len(tasks) <= 1:
#                 logger.info(f"Only one or no subtasks returned for task {self.task.id}. Skipping subtask creation.")
#                 return False
            
#             try:
#                 id_mapping = {task['task_id']: self.graph.get_next_task_id() for task in tasks}
#             except Exception as e:
#                 logger.error(f"Error creating ID mapping: {str(e)}")
#                 raise

#             task_with_out_edges = set()
#             all_task_ids = set()

#             for task in tasks:
#                 try:
#                     if not all(key in task for key in ['task_id', 'description', 'estimated_duration']):
#                         logger.warning(f"Skipping invalid task: {task}")
#                         continue
                    
#                     new_task_id = id_mapping[task['task_id']]
#                     dependencies = [id_mapping.get(dep, dep) for dep in task.get('dependencies', [])]
                    
#                     atomic_task = AtomicTask(
#                         id=new_task_id,
#                         description=task['description'],
#                         estimated_time=timedelta(minutes=int(task['estimated_duration'])),
#                         actions=task.get('actions', []),
#                         type=MessageType.TASK.value,
#                         status=Status.PENDING,
#                         priority=Priority.MEDIUM,
#                         data={'dependencies': dependencies}
#                     )
#                     node = NeuronNode(atomic_task, self.graph)
#                     logger.debug(f"Created atomic task: {atomic_task}")
#                     await self.graph.add_node(node)
#                     logger.debug(f"Added atomic task to graph: {self.graph.nodes}")
#                     # await self.graph.update_levels(new_task_id)
#                     all_task_ids.add(new_task_id)
#                     logger.debug(f"adding dependencies to new task {new_task_id}")
#                     for grandparent_id in grandparent_ids:
#                         try:
#                             if not dependencies:
#                                 await self.graph.add_dependency(grandparent_id, new_task_id)
#                                 logger.debug(f"added dependency from {grandparent_id} to {new_task_id}")
#                             await self.graph.remove_dependency(grandparent_id, parent_id)
#                             logger.debug(f"removed dependency from {grandparent_id} to {parent_id}")
#                         except Exception as e:
#                             logger.error(f"Error managing dependencies for grandparent {grandparent_id}: {str(e)}")
                    
#                     for dep_id in dependencies:
#                         task_with_out_edges.add(dep_id)
#                         try:
#                             if dep_id in self.graph.nodes:
#                                 logger.debug(f"Adding dependency from {dep_id} to {new_task_id}")
#                                 await self.graph.add_dependency(dep_id, new_task_id)
#                             else:
#                                 logger.warning(f"Dependency {dep_id} not found in graph for task {new_task_id}")
#                         except Exception as e:
#                             logger.error(f"Error adding dependency {dep_id} -> {new_task_id}: {str(e)}")
                    
#                     logger.debug(f"adding dependencies to node {new_task_id} from grandparent nodes {grandparent_ids}")
                    
#                     logger.debug(f"added dependencies to node {new_task_id} from grandparent nodes {grandparent_ids}")
#                 except Exception as e:
#                     logger.error(f"Error processing task {task.get('task_id', 'unknown')}: {str(e)}")

#             try:
#                 tasks_without_out_edges = all_task_ids - task_with_out_edges
#                 logger.debug(f"tasks_without_out_edges: {tasks_without_out_edges}")
#                 child_ids = list(self.graph.node_edges.get(parent_id, []))
#                 logger.debug(f"child_ids: {child_ids}")
#                 try:
#                     for task_id in tasks_without_out_edges:
#                         for child_id in child_ids:
#                             await self.graph.add_dependency(task_id, child_id)
#                             logger.debug(f"added dependency from {task_id} to {child_id}")
#                             await self.graph.remove_dependency(parent_id, child_id)
#                             logger.debug(f"removed dependencies from {parent_id} to {child_id}")
#                 except Exception as e:
#                     logger.error(f"Error managing dependencies for task without out edges {task_id}: {str(e)}")
#             except Exception as e:
#                 logger.error(f"Error processing tasks without out edges: {str(e)}")

#             try:
#                 logger.debug(f"deleting node {parent_id}")
#                 await self.delete_node()
#                 logger.debug(f"deleted node {parent_id}")
#             except Exception as e:
#                 logger.error(f"Error deleting parent node {parent_id}: {str(e)}")

#             logger.debug(f"Added dependencies to graph: {self.graph.node_edges}")
#             return True
#         except Exception as e:
#             logger.error(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
#             await self.handle_subtask_creation_error(e)
#             raise

#     async def handle_subtask_creation_error(self, e):
#         try:
#             logger.error(f"Error creating subtasks for task '{self.task.description}': {str(e)}")
#             if isinstance(e, RecursionError):
#                 logger.error(f"Cycle detected while adding dependencies for task '{self.task.description}'")
#                 for dep_id in self.graph.node_edges[self.id]:
#                     await self.graph.remove_dependency(self.id, dep_id)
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
#                     # result = await self.tool_manager.execute_action(action)
#                     # logger.info(f"Action result: {result}")
#                     # logger.debug(f"Task result: {result}")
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
#         self.set_state(NeuronNodeState.IN_PROGRESS)

#         try:
#             subtask_created = await self.should_create_subtasks()
#             if subtask_created:
#                 logger.info(f"Subtasks created for task: {self.task.id} - {self.task.description}")
#                 return True
#             else:
#                 await self.execute_task()
#                 return self.state == NeuronNodeState.COMPLETED
#         except Exception as e:
#             await self.handle_run_error(e)

#     async def should_create_subtasks(self):
#         try:
#             return await self.create_subtasks()
#         except Exception as e:
#             logger.error(f"Error in subtask creation for '{self.task.description}': {str(e)}")
#             await self.handle_subtask_creation_error(e)
#             raise

#     async def execute_task(self):
#         try:
#             success = await self.run_task()
#             if success:
#                 await self.handle_task_success()
#             else:
#                 await self.handle_task_failure()
#         except Exception as e:
#             logger.error(f"Error executing task '{self.task.description}': {str(e)}")
#             await self.handle_task_execution_error(e)
#             raise

#     async def handle_task_success(self):
#         logger.info(f"Task '{self.task.description}' completed successfully.")
#         self.set_state(NeuronNodeState.COMPLETED)
#         await self.graph.handle_completed_task(self.id)
#         self.success_count += 1

#     async def handle_task_failure(self):
#         logger.error(f"Task '{self.task.description}' failed.")
#         self.set_state(NeuronNodeState.FAILED)
#         self.failure_count += 1
#         await self.handle_failure()

#     async def handle_run_error(self, error):
#         logger.error(f"Error running task '{self.task.description}': {str(error)}")
#         self.set_state(NeuronNodeState.FAILED)
#         await self.handle_failure()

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
#                 await self.delete_node()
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

#     async def delete_node(self):
#         try:
#             logger.info(f"Deleting node: {self.task.id}")
#             await self.graph.delete_node(self.id)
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
#             # self.neuron_graph.set_root(root_node)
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

            