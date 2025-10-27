import re
from datetime import datetime, date, timedelta
from typing import Dict, Any, List
from fastapi import HTTPException, status
from pydantic import ValidationError, EmailStr
from uuid import uuid4
from bson import ObjectId # Import ObjectId for MongoDB updates

from app.models.farmer import FarmerCreate, FarmerInDB, FarmerOut, PersonalInfo, Address, FarmDetails
from app.utils.crypto_utils import encrypt_deterministic, hmac_hash # Import crypto functions
from app.config import settings

# Zambian NRC format: ######/##/#
NRC_PATTERN = re.compile(r"^\d{6}/\d{2}/\d$")
# Zambian phone format: +260xxxxxxxxx
PHONE_PATTERN = re.compile(r"^\+260\d{9}$")
# Reasonable bounds for Zambia GPS coordinates
ZAMBIA_LAT_RANGE = (-18.1, -8.1) # Approx South to North
ZAMBIA_LON_RANGE = (21.9, 33.7) # Approx West to East
MIN_FARMER_AGE_YEARS = 18

class FarmerService:
    @staticmethod
    def _validate_farmer_data(farmer_data: Dict[str, Any]) -> List[str]:
        """
        Internal validation method.
        Performs comprehensive validation based on Pydantic models and business rules.
        Returns a list of error messages if validation fails, otherwise an empty list.
        """
        errors = []

        # 1. Pydantic Validation (Structure & Types)
        try:
            FarmerCreate(**farmer_data) # Use FarmerCreate for basic input validation
        except ValidationError as e:
            for error in e.errors():
                field = ".".join(map(str, error.get('loc', ['unknown']))) # Handle potential missing 'loc'
                errors.append(f"Field '{field}': {error.get('msg', 'Invalid value')}")
            return errors # Stop if basic structure fails

        # 2. Business Rule Validations
        personal_info = farmer_data.get("personal_info", {})
        address_info = farmer_data.get("address", {})
        nrc = farmer_data.get("nrc_number") # Plain NRC from input
        dob_str = personal_info.get("date_of_birth")
        phone = personal_info.get("phone_primary")
        lat = address_info.get("gps_latitude")
        lon = address_info.get("gps_longitude")

        # NRC Format
        if nrc and not NRC_PATTERN.match(nrc):
            errors.append("Invalid NRC format. Expected ######/##/#")

        # Phone Format
        if phone and not PHONE_PATTERN.match(phone):
            errors.append("Invalid primary phone format. Expected +260xxxxxxxxx")

        # Date of Birth & Age Check
        if dob_str:
            try:
                # Ensure dob_str is treated as string if it's already date object (e.g., from JSON parse)
                dob = date.fromisoformat(str(dob_str))
                today = date.today()
                # Calculate age more accurately
                age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
                if age < MIN_FARMER_AGE_YEARS:
                    errors.append(f"Farmer must be at least {MIN_FARMER_AGE_YEARS} years old (Born: {dob_str}, Age: {age}).")
            except (ValueError, TypeError):
                errors.append("Invalid date_of_birth format or value. Expected YYYY-MM-DD")
            except Exception as e: # Catch unexpected date issues
                 errors.append(f"Could not calculate farmer age from date of birth: {e}")

        # GPS Coordinates Check
        if lat is not None and lon is not None:
            try:
                lat_f, lon_f = float(lat), float(lon)
                if not (ZAMBIA_LAT_RANGE[0] <= lat_f <= ZAMBIA_LAT_RANGE[1]):
                    errors.append(f"GPS Latitude ({lat_f}) is outside expected Zambian bounds ({ZAMBIA_LAT_RANGE[0]} to {ZAMBIA_LAT_RANGE[1]}).")
                if not (ZAMBIA_LON_RANGE[0] <= lon_f <= ZAMBIA_LON_RANGE[1]):
                     errors.append(f"GPS Longitude ({lon_f}) is outside expected Zambian bounds ({ZAMBIA_LON_RANGE[0]} to {ZAMBIA_LON_RANGE[1]}).")
            except (ValueError, TypeError):
                errors.append("GPS Latitude and Longitude must be valid numbers.")
        elif lat is not None or lon is not None:
             errors.append("Both GPS Latitude and Longitude must be provided together, or neither.")

        return errors

    @staticmethod
    def prepare_farmer_for_db(farmer_data: Dict[str, Any], creator_email: EmailStr) -> Dict[str, Any]:
        """
        Validates input data, encrypts/hashes NRC, adds system fields,
        and prepares a dictionary suitable for insertion into MongoDB
        based on the FarmerInDB model structure (but returns a dict).

        Raises HTTPException with 422 status if validation fails or 500 if crypto fails.
        """
        validation_errors = FarmerService._validate_farmer_data(farmer_data)
        if validation_errors:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"message": "Farmer data validation failed", "errors": validation_errors}
            )

        # Copy data to avoid modifying the original input dict
        db_data = farmer_data.copy()

        # Handle NRC
        plain_nrc = db_data.pop("nrc_number", None) # Remove plain NRC from dict to be saved
        if plain_nrc:
            try:
                db_data["nrc_encrypted"] = encrypt_deterministic(plain_nrc)
                db_data["nrc_hash"] = hmac_hash(plain_nrc)
            except ValueError as e: # Catch encryption/hashing errors from crypto_utils
                 raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to process NRC number: {e}"
                )
        else:
             # Ensure fields exist even if NRC wasn't provided (or was empty)
             db_data["nrc_encrypted"] = ""
             db_data["nrc_hash"] = ""


        # Add system fields for creation
        if "farmer_id" not in db_data: # Generate ID only if not already present (e.g., from sync)
             db_data["farmer_id"] = f"ZM-F-{uuid4().hex[:8].upper()}"
        # Use provided timestamp if available (e.g. from sync), else use current time
        db_data["created_at"] = db_data.get("created_at", datetime.utcnow())
        db_data["created_by"] = creator_email
        db_data["updated_at"] = db_data.get("updated_at", db_data["created_at"]) # Initially updated_at = created_at
        db_data["registration_status"] = db_data.get("registration_status", "pending") # Default if not set

        # Ensure lists/nested dicts are present even if empty in input, matching FarmerInDB
        db_data["identification_documents"] = db_data.get("identification_documents", [])
        db_data["personal_info"] = db_data.get("personal_info", {})
        db_data["address"] = db_data.get("address", {})
        db_data["farm_details"] = db_data.get("farm_details", {})

        # Convert date objects back to ISO strings for MongoDB compatibility
        if 'personal_info' in db_data and 'date_of_birth' in db_data['personal_info']:
             dob = db_data['personal_info']['date_of_birth']
             if isinstance(dob, date):
                 db_data['personal_info']['date_of_birth'] = dob.isoformat()

        # Return a dictionary ready for MongoDB insertion
        # We don't instantiate FarmerInDB directly here to avoid re-validation
        # and allow flexibility, but the dict structure matches FarmerInDB
        return db_data

    @staticmethod
    def prepare_farmer_update_data(update_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepares data specifically for updates ($set operation in MongoDB).
        Handles NRC update (re-encrypts/hashes if provided).
        Adds updated_at timestamp.
        Validates date format if provided.
        Returns a dictionary suitable for MongoDB's $set operator, using dot notation for nested fields.
        """
        set_data = {}

        # Handle potential NRC update - comes in as 'nrc_number'
        if "nrc_number" in update_payload:
            plain_nrc = update_payload["nrc_number"]
            if plain_nrc: # Only update if a non-empty NRC is provided
                try:
                    set_data["nrc_encrypted"] = encrypt_deterministic(plain_nrc)
                    set_data["nrc_hash"] = hmac_hash(plain_nrc)
                except ValueError as e:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=f"Failed to process updated NRC number: {e}"
                    )
            else:
                 # If empty string is passed for nrc_number, clear the crypto fields
                 set_data["nrc_encrypted"] = ""
                 set_data["nrc_hash"] = ""

        # Handle nested fields using dot notation for $set
        for key, value in update_payload.items():
            if key == "nrc_number": continue # Already handled

            if isinstance(value, dict):
                # Flatten nested dictionaries
                for sub_key, sub_value in value.items():
                     # Special handling for date_of_birth validation during update
                     if f"{key}.{sub_key}" == 'personal_info.date_of_birth':
                         try:
                             date.fromisoformat(str(sub_value))
                             set_data[f"{key}.{sub_key}"] = str(sub_value) # Store as ISO string
                         except (ValueError, TypeError):
                              raise HTTPException(
                                 status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                                 detail="Invalid date_of_birth format for update. Expected YYYY-MM-DD"
                              )
                     else:
                        set_data[f"{key}.{sub_key}"] = sub_value
            else:
                # Add top-level fields directly
                set_data[key] = value

        # Always update the timestamp
        set_data["updated_at"] = datetime.utcnow()

        # Remove fields that shouldn't be directly set via generic update
        set_data.pop("farmer_id", None)
        set_data.pop("created_at", None)
        set_data.pop("created_by", None)
        set_data.pop("_id", None) # Ensure MongoDB internal ID is not in $set

        return set_data

    @staticmethod
    def map_farmer_to_output(farmer_doc: Dict[str, Any]) -> FarmerOut:
        """
        Maps a farmer document retrieved from MongoDB to the FarmerOut model.
        Crucially, it *removes* sensitive fields like nrc_encrypted and nrc_hash.
        """
        # Create a copy to avoid modifying the original document
        output_data = farmer_doc.copy()

        # Remove sensitive fields before passing to the output model
        output_data.pop("nrc_encrypted", None)
        output_data.pop("nrc_hash", None)
        output_data.pop("_id", None) # Remove MongoDB internal ID

        # Ensure date_of_birth is passed correctly (it's stored as string)
        if 'personal_info' in output_data and 'date_of_birth' in output_data['personal_info']:
            try:
                # Ensure it's a valid date string before creating the model
                date.fromisoformat(str(output_data['personal_info']['date_of_birth']))
                # Pydantic v2 handles date string conversion automatically if the model field is 'date'
            except (ValueError, TypeError):
                 # Handle corrupted data gracefully - maybe log and set to None?
                 output_data['personal_info']['date_of_birth'] = None # Or raise an internal error

        # Use Pydantic's parse_obj to handle potential type conversions and validation
        # for the output model (more robust than direct instantiation)
        try:
             return FarmerOut.model_validate(output_data)
        except ValidationError as e:
             # This should ideally not happen if data in DB is consistent, but good to handle
             print(f"ERROR: Failed to map DB doc to FarmerOut for farmer_id {output_data.get('farmer_id')}: {e}")
             # Decide how to handle this - raise 500? Return partial data?
             # For now, raise 500 as it indicates an internal data consistency issue
             raise HTTPException(
                 status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                 detail="Internal error processing farmer data."
             )