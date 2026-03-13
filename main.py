import asyncio
import uvicorn

from api_gateway import app
from work_environment.environment import Environment

async def start_api():
    config = uvicorn.Config(app, host="0.0.0.0", port=8000)
    server = uvicorn.Server(config)
    await server.serve()

async def main():
    global_environment = Environment(name='global')
    print(global_environment.__dict__)
    global_environment.setup_sample_environment()
    await global_environment.run_simulation(24)  # Simulate for 24 time steps
    await start_api()

if __name__ == "__main__":
    asyncio.run(main())
