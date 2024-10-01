import aiohttp
from typing import Dict, Any
from tools.base import Base
from selenium import webdriver

class Web(Base):
    name = "web_browser"
    description = "Browse the web and fetch content from URLs"

    def __init__(self):
        super().__init__()
        self.driver = webdriver.Chrome()

    async def execute(self, url: str, **kwargs) -> Dict[str, Any]:
        """
        Fetch content from a given URL.

        Args:
            url (str): The URL to fetch content from.
            **kwargs: Additional parameters (unused in this tool).

        Returns:
            Dict[str, Any]: The fetched content and status.
        """
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                content = await response.text()
                return {"status": response.status, "content": content}