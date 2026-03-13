# integration/api_gateway.py

from fastapi import FastAPI, HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from fastapi.middleware.cors import CORSMiddleware  # Add this import
from pydantic import BaseModel
from typing import Dict, Any
import asyncio
import jwt
from datetime import datetime, timedelta
import os
import hashlib
from utils.logger import logger

# from integration.module_orchestrator import ModuleOrchestrator

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# JWT secret must be provided via environment variable
SECRET_KEY = os.environ.get("JWT_SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY environment variable must be set")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

class TaskRequest(BaseModel):
    module: str
    data: Dict[str, Any]

class TaskResponse(BaseModel):
    result: Dict[str, Any]

class TaskStatusResponse(BaseModel):
    status: str
    result: Dict[str, Any] = None

class LoginRequest(BaseModel):
    username: str
    password: str

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str

# orchestrator = ModuleOrchestrator(env='dev')  # or 'prod' for production
# logger = Logger(__name__, env='dev')  # or 'prod' for production

@app.on_event("startup")
async def startup_event():
    await orchestrator.initialize()
    asyncio.create_task(orchestrator.run())
    logger.info("API Gateway started")

@app.on_event("shutdown")
async def shutdown_event():
    # Implement graceful shutdown logic here
    logger.info("API Gateway shutting down")

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme)):
    logger.info(f"Validating token: {token[:10]}...")  # Log first 10 characters of token
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        logger.info(f"Decoded payload: {payload}")
        username: str = payload.get("sub")
        if username is None:
            logger.warning("Username not found in token payload")
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        logger.info(f"Authenticated user: {username}")
        return username
    except jwt.ExpiredSignatureError:
        logger.error("Token has expired")
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.PyJWTError as e:
        logger.error(f"PyJWTError: {str(e)}")
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

@app.post("/token")
async def login(request: LoginRequest):
    # Look up user credentials from environment
    expected_hash = os.environ.get(f"AUTH_USER_{request.username.upper()}")
    if not expected_hash:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    provided_hash = hashlib.sha256(request.password.encode()).hexdigest()
    if provided_hash != expected_hash:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(data={"sub": request.username})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, current_user: str = Depends(get_current_user)):
    logger.info(f"Chat request from user {current_user}: {request.message[:50]}...")  # Log first 50 chars of message
    try:
        # Here, implement your chat logic
        # response = await process_chat_message(request.message, current_user)
        # return ChatResponse(response=response)
        response = create_task(request.message, current_user)
        return ChatResponse(response=response)
    except Exception as e:
        logger.error(f"Error processing chat request: {str(e)}")
        raise HTTPException(status_code=500, detail="An error occurred while processing your request")

async def process_chat_message(message: str, user: str) -> str:
    # Implement your chat processing logic here
    # This could involve calling a language model, querying a database, etc.
    # For now, we'll just echo the message back
    return f"Echo: {message}"

@app.post("/task", response_model=TaskResponse)
async def create_task(request: TaskRequest, current_user: str = Depends(get_current_user)):
    logger.info(f"Received task request: {request.message[:50]}...")  # Log first 50 chars of message
    try:
        result = await orchestrator.process_task(request.message)
        return TaskResponse(result=result)
    except Exception as e:
        logger.error(f"Error processing task: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/status")
async def get_status(current_user: str = Depends(get_current_user)):
    logger.info(f"Status request from user: {current_user}")
    return orchestrator.get_module_status()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


