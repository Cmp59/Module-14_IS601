# main.py

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.security import HTTPBearer, HTTPAuthCredentials
from pydantic import BaseModel, Field, field_validator
from fastapi.exceptions import RequestValidationError
from app.operations import add, subtract, multiply, divide
from app.database import get_db, get_engine
from app.models import Base, User, Calculation
from app.factory import CalculationFactory
from app.schemas import UserCreate, UserRead, CalculationCreate, CalculationRead, UserRegister, UserLogin, Token
from app.security import hash_password, verify_password, create_access_token, decode_token
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
import uvicorn
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

# JWT Authentication
security = HTTPBearer()

def get_current_user(credentials: HTTPAuthCredentials = Depends(security), db: Session = Depends(get_db)) -> User:
    """
    Dependency to verify JWT token and return the current user.
    """
    token = credentials.credentials
    payload = decode_token(token)
    
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    try:
        user_id = int(user_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid token")
    
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user

# Initialize database tables on startup
@app.on_event("startup")
def startup_event():
    """Create all tables in the database on application startup."""
    try:
        Base.metadata.create_all(bind=get_engine())
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Failed to create database tables: {e}")

# Setup templates directory
templates = Jinja2Templates(directory="templates")

# Pydantic model for request data
class OperationRequest(BaseModel):
    a: float = Field(..., description="The first number")
    b: float = Field(..., description="The second number")

    @field_validator('a', 'b')  # Correct decorator for Pydantic 1.x
    def validate_numbers(cls, value):
        if not isinstance(value, (int, float)):
            raise ValueError('Both a and b must be numbers.')
        return value

# Pydantic model for successful response
class OperationResponse(BaseModel):
    result: float = Field(..., description="The result of the operation")

# Pydantic model for error response
class ErrorResponse(BaseModel):
    error: str = Field(..., description="Error message")

# Custom Exception Handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.error(f"HTTPException on {request.url.path}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail},
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Extracting error messages
    error_messages = "; ".join([f"{err['loc'][-1]}: {err['msg']}" for err in exc.errors()])
    logger.error(f"ValidationError on {request.url.path}: {error_messages}")
    return JSONResponse(
        status_code=400,
        content={"error": error_messages},
    )

@app.get("/")
async def read_root(request: Request):
    """
    Serve the index.html template.
    """
    return templates.TemplateResponse(request, "index.html")

@app.get("/register")
async def register_page(request: Request):
    """
    Serve the registration page.
    """
    return templates.TemplateResponse(request, "register.html")

@app.get("/login")
async def login_page(request: Request):
    """
    Serve the login page.
    """
    return templates.TemplateResponse(request, "login.html")

@app.get("/calculations-dashboard")
async def calculations_dashboard(request: Request):
    """
    Serve the calculations dashboard page for BREAD operations.
    """
    return templates.TemplateResponse(request, "calculations.html")

@app.get("/health")
def health_check():
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except (RuntimeError, SQLAlchemyError) as exc:
        logger.error("Database health check failed: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}

@app.post("/users", response_model=UserRead, status_code=201, responses={409: {"model": ErrorResponse}})
def create_user(user_data: UserCreate, db: Session = Depends(get_db)):
    user = User(
        username=user_data.username,
        email=user_data.email,
        password_hash=hash_password(user_data.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if getattr(exc.orig, "sqlstate", None) == "23505" and constraint in {
            "users_username_key", "users_email_key"
        }:
            raise HTTPException(status_code=409, detail="Username or email already exists") from exc
        logger.error("User creation failed due to a database integrity error")
        raise
    db.refresh(user)
    return user

@app.post("/register", response_model=Token, status_code=201, responses={400: {"model": ErrorResponse}, 409: {"model": ErrorResponse}})
def register_user(user_data: UserRegister, db: Session = Depends(get_db)):
    """
    Register a new user and return a JWT token.
    """
    logger.info(f"Registration attempt for email: {user_data.email}")
    
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        logger.warning(f"Registration failed: email already exists: {user_data.email}")
        raise HTTPException(status_code=409, detail="Email already registered")
    
    # Generate a unique username from email - use the full email without domain as base
    base_username = user_data.email.split("@")[0]
    username = base_username
    counter = 1
    
    # If username exists, append a counter until we find a unique one
    while db.query(User).filter(User.username == username).first():
        username = f"{base_username}{counter}"
        counter += 1
    
    logger.info(f"Creating user with email={user_data.email}, username={username}")
    user = User(
        username=username,
        email=user_data.email,
        password_hash=hash_password(user_data.password),
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
        logger.info(f"User created successfully: id={user.id}, email={user.email}")
    except IntegrityError as exc:
        db.rollback()
        logger.error(f"User registration failed due to a database error: {exc}")
        raise HTTPException(status_code=409, detail="Email already registered") from exc
    
    token = create_access_token(user.id, user.email)
    return Token(access_token=token, user_id=user.id, email=user.email)

@app.post("/login", response_model=Token, status_code=200, responses={401: {"model": ErrorResponse}})
def login_user(login_data: UserLogin, db: Session = Depends(get_db)):
    """
    Login user with email and password.
    Returns a JWT token if credentials are valid.
    """
    user = db.query(User).filter(User.email == login_data.email).first()
    
    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_access_token(user.id, user.email)
    return Token(access_token=token, user_id=user.id, email=user.email)

@app.post("/users/login", response_model=UserRead, status_code=200, responses={401: {"model": ErrorResponse}})
def login_user_legacy(login_data: UserLogin, db: Session = Depends(get_db)):
    """
    Legacy login endpoint for backward compatibility.
    Login user with email and password.
    Returns user data if credentials are valid.
    """
    user = db.query(User).filter(User.email == login_data.email).first()
    
    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    return user

@app.post("/add", response_model=OperationResponse, responses={400: {"model": ErrorResponse}})
async def add_route(operation: OperationRequest):
    """
    Add two numbers.
    """
    try:
        result = add(operation.a, operation.b)
        return OperationResponse(result=result)
    except Exception as e:
        logger.error(f"Add Operation Error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/subtract", response_model=OperationResponse, responses={400: {"model": ErrorResponse}})
async def subtract_route(operation: OperationRequest):
    """
    Subtract two numbers.
    """
    try:
        result = subtract(operation.a, operation.b)
        return OperationResponse(result=result)
    except Exception as e:
        logger.error(f"Subtract Operation Error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/multiply", response_model=OperationResponse, responses={400: {"model": ErrorResponse}})
async def multiply_route(operation: OperationRequest):
    """
    Multiply two numbers.
    """
    try:
        result = multiply(operation.a, operation.b)
        return OperationResponse(result=result)
    except Exception as e:
        logger.error(f"Multiply Operation Error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/divide", response_model=OperationResponse, responses={400: {"model": ErrorResponse}})
async def divide_route(operation: OperationRequest):
    """
    Divide two numbers.
    """
    try:
        result = divide(operation.a, operation.b)
        return OperationResponse(result=result)
    except ValueError as e:
        logger.error(f"Divide Operation Error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Divide Operation Internal Error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal Server Error")

@app.get("/calculations", response_model=list[CalculationRead], status_code=200)
def get_calculations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Browse (Read) all calculations for the current logged-in user.
    Returns all calculations belonging to the authenticated user.
    """
    calculations = db.query(Calculation).filter(Calculation.user_id == current_user.id).all()
    return calculations

@app.get("/calculations/{id}", response_model=CalculationRead, status_code=200, responses={404: {"model": ErrorResponse}, 403: {"model": ErrorResponse}})
def get_calculation(id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Read a specific calculation by ID.
    Only the owner of the calculation can view it.
    """
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    # Authorization check - ensure user owns the calculation
    if calc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not have permission to view this calculation")
    
    return calc

@app.post("/calculations", response_model=CalculationRead, status_code=201, responses={400: {"model": ErrorResponse}})
def create_calculation(calc_data: CalculationCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Add (Create) a new calculation.
    The calculation is automatically assigned to the current user.
    """
    try:
        result = CalculationFactory.execute(calc_data.type, calc_data.a, calc_data.b)
        
        calculation = Calculation(
            a=calc_data.a,
            b=calc_data.b,
            type=calc_data.type,
            result=result,
            user_id=current_user.id
        )
        
        db.add(calculation)
        db.commit()
        db.refresh(calculation)
        
        logger.info(f"Calculation created: id={calculation.id}, user_id={current_user.id}, type={calc_data.type}")
        return calculation
    except ValueError as e:
        logger.error(f"Validation error creating calculation: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating calculation: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/calculations/{id}", response_model=CalculationRead, status_code=200, responses={404: {"model": ErrorResponse}, 403: {"model": ErrorResponse}})
def update_calculation(id: int, calc_data: CalculationCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Edit (Update) a calculation.
    Only the owner can update their calculations.
    """
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    # Authorization check - ensure user owns the calculation
    if calc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not have permission to update this calculation")
    
    try:
        result = CalculationFactory.execute(calc_data.type, calc_data.a, calc_data.b)
        
        calc.a = calc_data.a
        calc.b = calc_data.b
        calc.type = calc_data.type
        calc.result = result
        
        db.commit()
        db.refresh(calc)
        
        logger.info(f"Calculation updated: id={id}, user_id={current_user.id}")
        return calc
    except ValueError as e:
        db.rollback()
        logger.error(f"Validation error updating calculation: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.error(f"Error updating calculation: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/calculations/{id}", status_code=204, responses={404: {"model": ErrorResponse}, 403: {"model": ErrorResponse}})
def delete_calculation(id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """
    Delete a calculation.
    Only the owner can delete their calculations.
    """
    calc = db.query(Calculation).filter(Calculation.id == id).first()
    
    if not calc:
        raise HTTPException(status_code=404, detail="Calculation not found")
    
    # Authorization check - ensure user owns the calculation
    if calc.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You do not have permission to delete this calculation")
    
    try:
        db.delete(calc)
        db.commit()
        logger.info(f"Calculation deleted: id={id}, user_id={current_user.id}")
        return None
    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting calculation: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
