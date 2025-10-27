from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId # Import ObjectId

from app.database import get_database
from app.models.farmer import FarmerCreate, FarmerOut
from app.models.user import UserInDB, UserRole
from app.services.farmer_service import FarmerService
from app.dependencies.roles import require_role, get_current_user

router = APIRouter()

# --- Endpoint Definitions ---

@router.post(
    "/farmers",
    response_model=FarmerOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new Farmer",
    dependencies=[Depends(require_role([UserRole.ADMIN, UserRole.OPERATOR]))]
)
async def create_farmer(
    farmer_in: FarmerCreate,
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: UserInDB = Depends(get_current_user) # Get user who performed action
):
    """
    Registers a new farmer in the system.

    Requires ADMIN or OPERATOR role.
    """
    # Check for duplicates based on NRC hash before creating
    if farmer_in.nrc_number:
        nrc_hash_to_check = FarmerService.hmac_hash(farmer_in.nrc_number)
        existing_farmer = await db.farmers.find_one({"nrc_hash": nrc_hash_to_check})
        if existing_farmer:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Farmer with this NRC number already exists (ID: {existing_farmer.get('farmer_id')})"
            )

    # Prepare data (validates, encrypts NRC, adds system fields)
    farmer_db_data = FarmerService.prepare_farmer_for_db(farmer_in.model_dump(), current_user.email)

    # Insert into database
    result = await db.farmers.insert_one(farmer_db_data)

    # Fetch the newly created farmer to return the complete object
    created_farmer_doc = await db.farmers.find_one({"_id": result.inserted_id})

    if not created_farmer_doc:
         raise HTTPException(
             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
             detail="Failed to retrieve newly created farmer."
         )

    # Map to output model (removes sensitive fields)
    return FarmerService.map_farmer_to_output(created_farmer_doc)


@router.get(
    "/farmers",
    response_model=List[FarmerOut],
    summary="List Farmers with Pagination",
    dependencies=[Depends(require_role([UserRole.ADMIN, UserRole.OPERATOR]))] # Or VIEWER if needed
)
async def list_farmers(
    db: AsyncIOMotorDatabase = Depends(get_database),
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of records to return")
):
    """
    Retrieves a list of farmers with pagination.

    Requires ADMIN or OPERATOR role.
    """
    farmers_cursor = db.farmers.find().skip(skip).limit(limit)
    farmers_list = await farmers_cursor.to_list(length=limit)

    # Map each document to the output model
    return [FarmerService.map_farmer_to_output(farmer_doc) for farmer_doc in farmers_list]


@router.get(
    "/farmers/{farmer_id}",
    response_model=FarmerOut,
    summary="Get Farmer by ID",
    dependencies=[Depends(require_role([UserRole.ADMIN, UserRole.OPERATOR]))] # Or VIEWER
)
async def get_farmer_by_id(
    farmer_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """
    Retrieves a single farmer by their unique Farmer ID (e.g., ZM-F-...).

    Requires ADMIN or OPERATOR role.
    """
    farmer_doc = await db.farmers.find_one({"farmer_id": farmer_id})
    if farmer_doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farmer with ID '{farmer_id}' not found"
        )
    return FarmerService.map_farmer_to_output(farmer_doc)


@router.put(
    "/farmers/{farmer_id}",
    response_model=FarmerOut,
    summary="Update Farmer Details",
    dependencies=[Depends(require_role([UserRole.ADMIN, UserRole.OPERATOR]))]
)
async def update_farmer(
    farmer_id: str,
    update_data: Dict[str, Any], # Allow partial updates with any fields
    db: AsyncIOMotorDatabase = Depends(get_database),
    current_user: UserInDB = Depends(get_current_user) # To log who updated
):
    """
    Updates details for an existing farmer. Allows partial updates.

    Requires ADMIN or OPERATOR role.
    """
    # Check if farmer exists
    existing_farmer = await db.farmers.find_one({"farmer_id": farmer_id})
    if existing_farmer is None:
         raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farmer with ID '{farmer_id}' not found"
        )

    # Prepare the update data ($set payload)
    # This handles NRC encryption/hashing if 'nrc_number' is in payload
    # Also adds 'updated_at' timestamp
    set_payload = FarmerService.prepare_farmer_update_data(update_data)

    # Optionally add who modified it (if you add this field to your model)
    # set_payload["last_modified_by"] = current_user.email

    if not set_payload:
         raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid fields provided for update."
        )

    result = await db.farmers.update_one(
        {"farmer_id": farmer_id},
        {"$set": set_payload}
    )

    if result.modified_count == 0 and result.matched_count > 0:
        # Matched but nothing changed (e.g., same data sent) - still return current data
        pass # Allow fetching the latest doc below
    elif result.matched_count == 0:
         # This case should be caught by the initial check, but good to handle
         raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farmer with ID '{farmer_id}' not found during update."
        )

    # Fetch the updated document to return
    updated_farmer_doc = await db.farmers.find_one({"farmer_id": farmer_id})
    if updated_farmer_doc is None:
         raise HTTPException(
             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
             detail="Failed to retrieve farmer after update."
         )

    return FarmerService.map_farmer_to_output(updated_farmer_doc)


@router.delete(
    "/farmers/{farmer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a Farmer",
    dependencies=[Depends(require_role([UserRole.ADMIN]))] # ADMIN only
)
async def delete_farmer(
    farmer_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database)
):
    """
    Deletes a farmer record from the system.

    Requires ADMIN role.
    """
    result = await db.farmers.delete_one({"farmer_id": farmer_id})
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Farmer with ID '{farmer_id}' not found"
        )
    # No content to return on successful deletion
    return None