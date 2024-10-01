
class Voice(Base):
    name = "voice"
    description = "Use voice to communicate with the user"

    def __init__(self):
        super().__init__()
        self.client = openai.OpenAI()
        self.api_key = os.getenv("OPENAI_API_KEY")
        
    async def execute(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """
        Use voice to communicate with the user.

        Args:
            prompt (str): The prompt to communicate with the user.
            **kwargs: Additional parameters (unused in this tool).

        Returns:
            Dict[str, Any]: The response from the user.
        """
        # Implement voice communication logic here

        