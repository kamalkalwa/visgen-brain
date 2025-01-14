import asyncio
import websockets
import json
from utils.logger import logger

class GraphWebSocketServer:
    def __init__(self):
        self.clients = set()
        self.port = 8765
        self.host = "localhost"

    async def register(self, websocket):
        self.clients.add(websocket)
        logger.info(f"Client {id(websocket)} connected. Total clients: {len(self.clients)}")

    async def unregister(self, websocket):
        self.clients.remove(websocket)
        logger.info(f"Client {id(websocket)} disconnected. Total clients: {len(self.clients)}")

    async def send_update(self, message):
        if not self.clients:
            logger.warning(f"No clients connected. Update not sent. Current clients: {self.clients}")
            return

        logger.info(f"Attempting to send update to {len(self.clients)} clients")
        logger.debug(f"Update message: {json.dumps(message)}")
        
        disconnected_clients = set()
        for client in self.clients:
            try:
                await client.send(json.dumps(message))
            except websockets.exceptions.ConnectionClosed:
                logger.info(f"Client {id(client)} appears to be disconnected")
                disconnected_clients.add(client)
            except Exception as e:
                logger.error(f"Error sending update to client {id(client)}: {str(e)}")
                disconnected_clients.add(client)
        
        # Clean up disconnected clients
        for client in disconnected_clients:
            await self.unregister(client)
        
        if disconnected_clients:
            logger.info(f"Removed {len(disconnected_clients)} disconnected clients")
        else:
            logger.info("Update sent successfully to all clients")
    async def ws_handler(self, websocket, path):
        client_id = id(websocket)
        logger.info(f"ws_handler called for client {client_id}")
        try:
            await self.register(websocket)
            logger.info(f"Client {client_id} registered successfully. Total clients: {len(self.clients)}")
            
            logger.info(f"WebSocket connection established: {client_id}")
            logger.info("Entering message loop")
            async for message in websocket:
                logger.debug(f"Received message from {client_id}: {message}")
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"WebSocket connection closed for {client_id}")
        except Exception as e:
            logger.error(f"Error handling WebSocket connection for {client_id}: {str(e)}")
        finally:
            await self.unregister(websocket)
            logger.info(f"Client {client_id} unregistered. Total clients: {len(self.clients)}")

    async def start_server(self):
        logger.info(f"Starting WebSocket server on {self.host}:{self.port}")
        self.server = await websockets.serve(self.ws_handler, self.host, self.port)
        logger.info(f"WebSocket server started on {self.host}:{self.port}")
        logger.info("WebSocket server is now running and waiting for connections")
        # return server  # Return the server object


    async def stop_server(self):
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            logger.info("WebSocket server stopped")

    async def run_server(self):
        await self.start_server()
        try:
            await asyncio.Future()  # Run forever
        except asyncio.CancelledError:
            await self.stop_server()

# if __name__ == "__main__":
#     graph_ws_server = GraphWebSocketServer()
#     asyncio.run(graph_ws_server.start_server())
