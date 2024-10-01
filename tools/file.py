import os
import shutil
from typing import Dict, Any
from tools.base import Base
from utils.logger import logger

class File(Base):
    name = "file"
    description = "Perform file operations such as read, write, copy, move, and delete"

    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing file action: {action} with kwargs: {kwargs}")
        try:
            action_map = {
                "read": self.read_file,
                "write": self.write_file,
                "copy": self.copy_file,
                "move": self.move_file,
                "delete": self.delete_file,
                "list": self.list_directory
            }

            if action in action_map:
                return await action_map[action](**kwargs)
            else:
                raise ValueError(f"Unknown file action: {action}")
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def read_file(self, **kwargs) -> Dict[str, Any]:
        path = kwargs.get('path')
        with open(path, 'r') as file:
            content = file.read()
        return {"status": "success", "action": "read", "content": content}

    async def write_file(self, **kwargs) -> Dict[str, Any]:
        path = kwargs.get('path')
        content = kwargs.get('content')
        mode = kwargs.get('mode', 'w')
        with open(path, mode) as file:
            file.write(content)
        return {"status": "success", "action": "write"}

    async def copy_file(self, **kwargs) -> Dict[str, Any]:
        src = kwargs.get('src')
        dst = kwargs.get('dst')
        shutil.copy2(src, dst)
        return {"status": "success", "action": "copy"}

    async def move_file(self, **kwargs) -> Dict[str, Any]:
        src = kwargs.get('src')
        dst = kwargs.get('dst')
        shutil.move(src, dst)
        return {"status": "success", "action": "move"}

    async def delete_file(self, **kwargs) -> Dict[str, Any]:
        path = kwargs.get('path')
        os.remove(path)
        return {"status": "success", "action": "delete"}

    async def list_directory(self, **kwargs) -> Dict[str, Any]:
        path = kwargs.get('path')
        files = os.listdir(path)
        return {"status": "success", "action": "list", "files": files}