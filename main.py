import asyncio
import os
import uvicorn

from api_gateway import app

async def start_api():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    config = uvicorn.Config(app, host=host, port=port)
    server = uvicorn.Server(config)
    await server.serve()

async def main():
    # Run simulation only when explicitly requested
    if os.environ.get("RUN_SIMULATION", "").lower() == "true":
        from work_environment.environment import Environment
        global_environment = Environment(name='global')
        global_environment.setup_sample_environment()
        await global_environment.run_simulation(24)

    await start_api()

if __name__ == "__main__":
    asyncio.run(main())
