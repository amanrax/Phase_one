from pydantic import BaseModel, Field, HttpUrl, EmailStr # Added EmailStr
from typing import Optional, List
from datetime import datetime, date
from uuid import UUID, uuid4
import re # Import re for patterns

# --- Sub-models for nesting ---

class PersonalInfo(BaseModel):
    first_name: str
    last_name: str
    # CORRECTED: Use pattern instead of regex
    phone_primary: str = Field(..., pattern=r"^\+260\d{9}$") # Zambian format +260xxxxxxxxx
    # CORRECTED: Use pattern instead of regex
    phone_secondary: Optional[str] = Field(None, pattern=r"^\+260\d{9}$") # Also validate secondary if present
    date_of_birth: date
    gender: str # Consider using an Enum: Literal["male", "female", "other"]

class Address(BaseModel):
    province: str
    district: str
    chiefdom: str
    locality: str # Also known as Zone/Village
    # Use Field constraints for GPS
    gps_latitude: Optional[float] = Field(None, ge=-18.1, le=-8.1) # Added validation range
    gps_longitude: Optional[float] = Field(None, ge=21.9, le=33.7) # Added validation range

class FarmDetails(BaseModel):
    total_land_holding: float = Field(..., gt=0) # in hectares
    crops_grown: List[str] = Field(default_factory=list)
    livestock: List[str] = Field(default_factory=list)
    farming_experience_years: int = Field(..., ge=0)
    has_irrigation: bool = False

class IdentificationDocument(BaseModel):
    doc_type: str # e.g., "nrc", "passport", "driver_license"
    doc_path: str # Path to the uploaded file relative to /uploads
    verified: bool = False
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)

# --- Main Farmer Models ---

class FarmerBase(BaseModel):
    personal_info: PersonalInfo
    address: Address
    farm_details: FarmDetails
    # CORRECTED: Use pattern instead of regex
    nrc_number: str = Field(..., pattern=r"^\d{6}/\d{2}/\d$") # e.g., 123456/12/1

class FarmerCreate(FarmerBase):
    """Model for creating a new farmer (input from API/Sync)"""
    temp_id: Optional[str] = None # For matching with mobile app during sync

class FarmerInDB(BaseModel):
    """Model representing a farmer document stored in MongoDB"""
    # Use ObjectId for _id if interacting directly, but often excluded
    # _id: ObjectId = Field(default_factory=ObjectId, alias="_id")

    farmer_id: str = Field(default_factory=lambda: f"ZM-F-{uuid4().hex[:8].upper()}")

    # Nested data using the sub-models
    personal_info: PersonalInfo
    address: Address
    farm_details: FarmDetails

    # Sensitive data fields (NRC is processed, not stored directly)
    nrc_encrypted: str
    nrc_hash: str # Indexed for searching

    # System fields
    registration_status: str = "pending" # pending, verified, rejected
    photo_path: Optional[str] = None
    id_card_path: Optional[str] = None
    identification_documents: List[IdentificationDocument] = Field(default_factory=list)

    # Timestamps & Audit
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None
    created_by: EmailStr # Email of the operator/admin

    class Config:
        # Pydantic V2 uses model_config dictionary
        pass


class FarmerOut(BaseModel):
    """Model for sending farmer data to the client (output) - excludes sensitive info"""
    farmer_id: str

    # Nested data
    personal_info: PersonalInfo
    address: Address
    farm_details: FarmDetails

    # System fields (excluding sensitive NRC parts)
    registration_status: str
    photo_path: Optional[str] = None
    id_card_path: Optional[str] = None
    identification_documents: List[IdentificationDocument] = Field(default_factory=list)

    # Timestamps & Audit
    created_at: datetime
    updated_at: Optional[datetime] = None
    created_by: EmailStr

    class Config:
        # Pydantic V2 uses model_config dictionary
        pass