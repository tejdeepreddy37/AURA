import logging
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import text

from app.core.config import settings
from app.core.database import Base, engine, SessionLocal
from app.models.session import Session
from app.models.auth import User, RoleName, OTPRecord, AuthRateLimit
from contextlib import asynccontextmanager
from app.services.auth_service import AuthService, decode_jwt_token
from app.services.email_service import EmailService
from app.api.v1.api import api_router
from app.core.errors import AuraException

# Configure logging without sensitive data
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("aura")

from app.core.database import Base, engine, SessionLocal, run_migrations

# Create database tables automatically & run schema migrations
Base.metadata.create_all(bind=engine)
run_migrations()

@asynccontextmanager
async def lifespan(app: FastAPI):
    EmailService.log_configuration_status()
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AURA AI — Agentic Unified Reasoning Assistance API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)



# Setup CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_private_network=True,
)

# Request ID Middleware
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID")
    if not request_id:
        request_id = str(uuid.uuid4())
    
    # Store request_id in request state for access in endpoints and exception handlers
    request.state.request_id = request_id
    
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response

# Session Authorization Middleware (Cross-User Session IDOR Protection)
@app.middleware("http")
async def session_authorization_middleware(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)

    path = request.url.path
    session_id = None
    
    if path.startswith("/api/v1/sessions/"):
        parts = path[len("/api/v1/sessions/"):].split("/")
        if parts and parts[0]:
            session_id = parts[0]
    elif "session_id" in request.query_params:
        session_id = request.query_params["session_id"]
        
    if session_id:
        req_id = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or str(uuid.uuid4())
        with SessionLocal() as db:
            session = db.query(Session).filter(Session.id == session_id).first()
            if session and session.user_id is not None:
                auth_header = request.headers.get("Authorization")
                if not auth_header or not auth_header.startswith("Bearer "):
                    return JSONResponse(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        content={
                            "error_code": "UNAUTHENTICATED",
                            "message": "Authentication required to access this session.",
                            "detail": "Authentication required to access this session.",
                            "details": {"session_id": session_id},
                            "request_id": req_id,
                            "timestamp": datetime.now(timezone.utc).isoformat()
                        },
                        headers={"X-Request-ID": req_id}
                    )
                token = auth_header[7:].strip()
                try:
                    payload = decode_jwt_token(token)
                    user_id = payload.get("sub")
                    if not user_id:
                        return JSONResponse(
                            status_code=status.HTTP_401_UNAUTHORIZED,
                            content={
                                "error_code": "UNAUTHENTICATED",
                                "message": "Invalid token claims: missing sub",
                                "detail": "Invalid token claims: missing sub",
                                "details": {},
                                "request_id": req_id,
                                "timestamp": datetime.now(timezone.utc).isoformat()
                            },
                            headers={"X-Request-ID": req_id}
                        )
                    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
                    if not user:
                        return JSONResponse(
                            status_code=status.HTTP_401_UNAUTHORIZED,
                            content={
                                "error_code": "UNAUTHENTICATED",
                                "message": "User not found or inactive",
                                "detail": "User not found or inactive",
                                "details": {},
                                "request_id": req_id,
                                "timestamp": datetime.now(timezone.utc).isoformat()
                            },
                            headers={"X-Request-ID": req_id}
                        )
                    token_time = payload.get("token_ts", payload.get("iat"))
                    if token_time is not None and user.updated_at is not None:
                        user_updated_utc = user.updated_at if user.updated_at.tzinfo else user.updated_at.replace(tzinfo=timezone.utc)
                        if token_time < user_updated_utc.timestamp():
                            return JSONResponse(
                                status_code=status.HTTP_401_UNAUTHORIZED,
                                content={
                                    "error_code": "TOKEN_REVOKED",
                                    "message": "Token was invalidated due to password change. Please log in again.",
                                    "detail": "Token was invalidated due to password change. Please log in again.",
                                    "details": {},
                                    "request_id": req_id,
                                    "timestamp": datetime.now(timezone.utc).isoformat()
                                },
                                headers={"X-Request-ID": req_id}
                            )
                    if user.id != session.user_id:
                        roles = AuthService.get_user_roles(db, user.id)
                        if RoleName.SUPER_ADMIN.value not in roles:
                            return JSONResponse(
                                status_code=status.HTTP_403_FORBIDDEN,
                                content={
                                    "error_code": "FORBIDDEN",
                                    "message": "Access denied: You do not have permission to access this session.",
                                    "detail": "Access denied: You do not have permission to access this session.",
                                    "details": {"session_id": session_id},
                                    "request_id": req_id,
                                    "timestamp": datetime.now(timezone.utc).isoformat()
                                },
                                headers={"X-Request-ID": req_id}
                            )
                except ValueError as e:
                    return JSONResponse(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        content={
                            "error_code": "UNAUTHENTICATED",
                            "message": f"Token validation error: {str(e)}",
                            "detail": f"Token validation error: {str(e)}",
                            "details": {},
                            "request_id": req_id,
                            "timestamp": datetime.now(timezone.utc).isoformat()
                        },
                        headers={"X-Request-ID": req_id}
                    )

    response = await call_next(request)
    return response

# Exception handlers
@app.exception_handler(AuraException)
async def aura_exception_handler(request: Request, exc: AuraException):
    req_id = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or str(uuid.uuid4())
    content = {
        "error_code": exc.error_code,
        "message": exc.message,
        "detail": exc.message,
        "details": exc.details,
        "request_id": req_id,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
        headers={"X-Request-ID": req_id}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    req_id = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or str(uuid.uuid4())
    safe_errors = []
    for err in exc.errors():
        safe_errors.append({
            "loc": [str(loc_item) for loc_item in err.get("loc", [])],
            "msg": err.get("msg", "Validation error"),
            "type": err.get("type", "value_error")
        })
    content = {
        "error_code": "VALIDATION_ERROR",
        "message": "Request validation failed.",
        "detail": "Request validation failed.",
        "details": {"errors": safe_errors},
        "request_id": req_id,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=content,
        headers={"X-Request-ID": req_id}
    )

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    req_id = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or str(uuid.uuid4())
    
    if isinstance(exc.detail, dict) and "error_code" in exc.detail:
        error_code = exc.detail.get("error_code", f"HTTP_{exc.status_code}")
        message = exc.detail.get("message", "An HTTP error occurred.")
        details = exc.detail.get("details", {})
    else:
        status_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHENTICATED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            422: "VALIDATION_ERROR",
            500: "INTERNAL_SERVER_ERROR",
            503: "SERVICE_UNAVAILABLE"
        }
        error_code = status_map.get(exc.status_code, f"HTTP_{exc.status_code}")
        message = str(exc.detail) if exc.detail else "An HTTP error occurred."
        details = {}
    
    content = {
        "error_code": error_code,
        "message": message,
        "detail": message,
        "details": details,
        "request_id": req_id,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    headers = {"X-Request-ID": req_id}
    if getattr(exc, "headers", None):
        headers.update(exc.headers)
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
        headers=headers
    )

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    req_id = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or str(uuid.uuid4())
    logger.error(f"[{req_id}] Unhandled exception on {request.url.path}: {str(exc)}", exc_info=True)
    content = {
        "error_code": "INTERNAL_SERVER_ERROR",
        "message": "An unexpected internal error occurred while processing the request.",
        "detail": "An unexpected internal error occurred while processing the request.",
        "details": {},
        "request_id": req_id,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    return JSONResponse(
        status_code=500,
        content=content,
        headers={"X-Request-ID": req_id}
    )

# Include v1 API router
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/health", tags=["system"])
def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "identity": settings.PROJECT_FULL_NAME
    }

@app.get("/ready", tags=["system"])
def readiness_check():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {
            "status": "ready",
            "database": "connected",
            "service": settings.PROJECT_NAME
        }
    except Exception as e:
        logger.error(f"Readiness probe failed: {e}")
        req_id = str(uuid.uuid4())
        return JSONResponse(
            status_code=503,
            content={
                "error_code": "SERVICE_UNAVAILABLE",
                "message": "Database is unavailable or not ready.",
                "details": {},
                "status": "unavailable",
                "request_id": req_id,
                "timestamp": datetime.now(timezone.utc).isoformat()
            },
            headers={"X-Request-ID": req_id}
        )
