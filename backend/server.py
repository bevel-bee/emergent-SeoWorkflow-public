from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime
import httpx
import asyncio

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI(title="SEO Form Webhook Service", version="1.0.0")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# N8N Webhook URLs
N8N_BLOG_GENERATE_URL = "https://n8n.job4now.com/webhook-test/BlogGenerate"
N8N_H2_MANAGER_URL = "https://n8n.job4now.com/webhook-test/Blogh2manager"
N8N_H3_MANAGER_URL = "https://n8n.job4now.com/webhook-test/Blogh3manager"

# Define Models
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class StatusCheckCreate(BaseModel):
    client_name: str

class SEOFormSubmission(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    topic: str = Field(..., description="Blog topic")
    description: str = Field(..., description="Brief description or purpose of the blog")
    mode: str = Field(..., description="Preferred writing mode/format")
    tone: str = Field(..., description="Preferred writing tone")
    audience: str = Field(..., description="Target audience")
    sectionsInclude: str = Field(..., description="Sections to include")
    sectionsExclude: str = Field(..., description="Sections to exclude")
    instructions: str = Field(..., description="Additional instructions")
    fullName: str = Field(..., description="Customer full name")
    email: EmailStr = Field(..., description="Customer email")
    status: str = Field(default="submitted", description="Form submission status")
    n8n_response: Optional[dict] = Field(default=None, description="N8N webhook response")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class SEOFormSubmissionCreate(BaseModel):
    topic: str
    description: str
    mode: str
    tone: str
    audience: str
    sectionsInclude: str
    sectionsExclude: str
    instructions: str
    fullName: str
    email: EmailStr

class SEOFormResponse(BaseModel):
    success: bool
    message: str
    submissionId: str
    data: Optional[dict] = None

# Existing routes
@api_router.get("/")
async def root():
    return {"message": "SEO Form Webhook Service is running"}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.dict()
    status_obj = StatusCheck(**status_dict)
    _ = await db.status_checks.insert_one(status_obj.dict())
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find().to_list(1000)
    return [StatusCheck(**status_check) for status_check in status_checks]

# New SEO Form routes
@api_router.post("/seo-form", response_model=SEOFormResponse)
async def submit_seo_form(form_data: SEOFormSubmissionCreate):
    """
    Submit SEO form and trigger N8N workflow
    """
    try:
        # Create submission object
        submission = SEOFormSubmission(**form_data.dict())
        
        # Prepare payload for N8N webhook
        n8n_payload = {
            "topic": form_data.topic,
            "description": form_data.description,
            "mode": form_data.mode,
            "tone": form_data.tone,
            "audience": form_data.audience,
            "sectionsInclude": form_data.sectionsInclude,
            "sectionsExclude": form_data.sectionsExclude,
            "instructions": form_data.instructions,
            "fullName": form_data.fullName,
            "email": str(form_data.email)
        }
        
        # Send to N8N webhook
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                N8N_BLOG_GENERATE_URL,
                json=n8n_payload,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                submission.status = "processing"
                submission.n8n_response = response.json() if response.text else {"status": "sent"}
            else:
                submission.status = "failed"
                submission.n8n_response = {
                    "error": f"N8N webhook failed with status {response.status_code}",
                    "response": response.text
                }
        
        # Store submission in database
        await db.seo_submissions.insert_one(submission.dict())
        
        return SEOFormResponse(
            success=submission.status != "failed",
            message="SEO form submitted successfully" if submission.status != "failed" else "Failed to process SEO form",
            submissionId=submission.id,
            data=submission.n8n_response
        )
        
    except httpx.TimeoutException:
        # Store submission even if webhook times out
        submission.status = "timeout"
        submission.n8n_response = {"error": "N8N webhook timeout"}
        await db.seo_submissions.insert_one(submission.dict())
        
        return SEOFormResponse(
            success=False,
            message="Form submitted but processing timed out. You will receive an email when complete.",
            submissionId=submission.id,
            data={"status": "timeout"}
        )
        
    except Exception as e:
        logger.error(f"Error submitting SEO form: {str(e)}")
        
        # Store failed submission
        submission.status = "error"
        submission.n8n_response = {"error": str(e)}
        await db.seo_submissions.insert_one(submission.dict())
        
        raise HTTPException(
            status_code=500, 
            detail=f"Internal server error: {str(e)}"
        )

@api_router.get("/seo-form/{submission_id}")
async def get_seo_submission(submission_id: str):
    """
    Get SEO form submission status
    """
    submission = await db.seo_submissions.find_one({"id": submission_id})
    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")
    
    return {
        "id": submission["id"],
        "status": submission["status"],
        "timestamp": submission["timestamp"],
        "response": submission.get("n8n_response")
    }

@api_router.get("/seo-form", response_model=List[dict])
async def get_all_seo_submissions():
    """
    Get all SEO form submissions (admin endpoint)
    """
    submissions = await db.seo_submissions.find().sort("timestamp", -1).to_list(100)
    return [{
        "id": sub["id"],
        "fullName": sub["fullName"],
        "email": sub["email"],
        "topic": sub["topic"],
        "status": sub["status"],
        "timestamp": sub["timestamp"]
    } for sub in submissions]

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()