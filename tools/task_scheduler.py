import schedule
import time
import threading
from typing import Dict, Any, Callable
from tools.base import Base
from utils.logger import logger

class TaskScheduler(Base):
    name = "task_scheduler"
    description = "Schedule and manage tasks"

    def __init__(self):
        super().__init__()
        self.tasks = []

    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing task scheduler action: {action} with kwargs: {kwargs}")
        try:
            action_map = {
                "add": self.add_task,
                "run": self.run_tasks,
                "clear": self.clear_tasks
            }

            if action in action_map:
                return await action_map[action](**kwargs)
            else:
                raise ValueError(f"Unknown task scheduler action: {action}")
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def add_task(self, **kwargs) -> Dict[str, Any]:
        task_name = kwargs.get('task_name')
        interval = kwargs.get('interval', 1)  # Default to 1 minute
        unit = kwargs.get('unit', 'minutes')  # Can be 'seconds', 'minutes', 'hours', 'days'

        if unit == 'seconds':
            schedule.every(interval).seconds.do(self.run_task, task_name)
        elif unit == 'minutes':
            schedule.every(interval).minutes.do(self.run_task, task_name)
        elif unit == 'hours':
            schedule.every(interval).hours.do(self.run_task, task_name)
        elif unit == 'days':
            schedule.every(interval).days.do(self.run_task, task_name)

        self.tasks.append(task_name)
        return {"status": "success", "action": "add", "task_name": task_name}

    async def run_tasks(self) -> None:
        while True:
            schedule.run_pending()
            time.sleep(1)

    async def clear_tasks(self) -> Dict[str, Any]:
        schedule.clear()
        self.tasks.clear()
        return {"status": "success", "action": "clear", "message": "All tasks cleared"}

    def run_task(self, task_name: str) -> None:
        logger.info(f"Running scheduled task: {task_name}")
        # Here you can define what the task does
        print(f"Task {task_name} executed.")