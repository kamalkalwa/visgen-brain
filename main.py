import asyncio

import sys
import importlib
import threading

# Store loaded modules initially to track new imports
loaded_modules = set(sys.modules.keys())
lock = threading.Lock()

def import_tracker(frame, event, arg):
    """
    Tracks imports dynamically using sys.setprofile. It will print an alert
    if a circular import is detected.
    """
    # Monitor only the import call events
    if event == 'call':
        code_obj = frame.f_code
        module_name = frame.f_globals.get('__name__', '')
        
        # Only track imports for non-built-in modules
        if module_name and module_name not in loaded_modules:
            with lock:
                # If the module is already in sys.modules but not fully loaded, circular import
                if module_name in sys.modules and sys.modules[module_name] is None:
                    print(f"⚠️ Warning: Circular import detected: {module_name}")
                else:
                    loaded_modules.add(module_name)
                    print(f"Imported module: {module_name}")

def enable_import_tracking():
    """
    Enables tracking of all import calls dynamically across the running program.
    """
    sys.setprofile(import_tracker)

def disable_import_tracking():
    """
    Disables the import tracking.
    """
    sys.setprofile(None)

# # Enable tracking when the script runs
# enable_import_tracking()
disable_import_tracking()

# # Example of module import (just replace with your code's imports)
# try:
#     import your_module  # Replace 'your_module' with actual modules
# except ImportError as e:
#     print(f"Import Error: {e}")

# # Your main code logic goes here

# # Disable tracking if no longer needed
# disable_import_tracking()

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
    import uvicorn
    asyncio.run(main())
