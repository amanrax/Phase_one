from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .database import connect_to_mongo, close_mongo_connection, get_database
from .routes import auth, farmers # Import farmers router

app = FastAPI(
    title="Zambian Farmer Support System - API",
    description="Backend API for managing farmer data, inventory, and mobile sync.",
    version="1.0.0"
)

# --- Middleware ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to your frontend's URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Database Connection Lifecycle ---
@app.on_event("startup")
async def startup_db_client():
    await connect_to_mongo()

@app.on_event("shutdown")
async def shutdown_db_client():
    await close_mongo_connection()

# --- Static File Serving ---
# This creates a public folder for user-uploaded photos, docs, etc.
# /uploads/photos/farmer1.jpg will be accessible at http://.../uploads/photos/farmer1.jpg
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# --- Root Endpoint ---
@app.get("/health", tags=["Health Check"])
async def health_check():
    """
    Health check endpoint to verify API and DB connectivity.
    """
    try:
        # Check database connection
        db = get_database()
        await db.command("ping")
        return {"status": "ok", "database_connection": "ok"}
    except Exception as e:
        return {"status": "error", "database_connection": "failed", "detail": str(e)}

# --- Routers (We will add these next) ---
# from .routes import auth, farmers, sync, uploads
app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(farmers.router, prefix="/api", tags=["Farmers"])
# app.include_router(sync.router, prefix="/api", tags=["Sync"])
# app.include_router(uploads.router, prefix="/api", tags=["Uploads"])