import base64
import hashlib
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from app.config import settings
import hmac # Use hmac module for standard HMAC-SHA256

# Use a salt derived from the JWT secret for HMAC, or define a separate one
# Using a fixed salt ensures the HMAC is consistent for the same input value
HMAC_KEY = hashlib.sha256(settings.JWT_SECRET.encode()).digest()[:16] # Use first 16 bytes as key

# Deterministic AES-GCM encryption using a fixed nonce derived from input hash
# WARNING: Deterministic encryption leaks information (if two inputs are the same,
# their ciphertexts will be the same). Consider if this is acceptable for NRCs.
# If uniqueness is required, use a randomly generated nonce per encryption.
def encrypt_deterministic(value: str) -> str:
    """Encrypts a string deterministically using AES-GCM."""
    if not value:
        return ""
    try:
        key = hashlib.sha256(settings.JWT_SECRET.encode()).digest() # 32-byte key
        # Use HMAC-SHA1 of value with a secret key as nonce (more secure than just SHA1)
        nonce = hmac.new(HMAC_KEY, value.encode(), hashlib.sha1).digest()[:12] # 12-byte nonce for GCM

        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
        ciphertext, tag = cipher.encrypt_and_digest(value.encode('utf-8'))
        # Combine nonce, tag, and ciphertext for storage
        # Nonce (12) + Tag (16) + Ciphertext
        encrypted_data = nonce + tag + ciphertext
        return base64.urlsafe_b64encode(encrypted_data).decode('utf-8')
    except Exception as e:
        print(f"Error encrypting value: {e}")
        # Decide how to handle encryption errors - raise or return placeholder?
        raise ValueError("Encryption failed") from e


def decrypt_deterministic(encrypted_b64: str) -> str:
    """Decrypts a deterministically encrypted string."""
    if not encrypted_b64:
        return ""
    try:
        encrypted_data = base64.urlsafe_b64decode(encrypted_b64.encode('utf-8'))
        key = hashlib.sha256(settings.JWT_SECRET.encode()).digest()

        # Extract nonce, tag, and ciphertext
        nonce = encrypted_data[:12]
        tag = encrypted_data[12:28] # AES-GCM tag is typically 16 bytes
        ciphertext = encrypted_data[28:]

        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
        # Decrypt and verify tag simultaneously
        decrypted_value = cipher.decrypt_and_verify(ciphertext, tag)
        return decrypted_value.decode('utf-8')
    except (ValueError, KeyError, TypeError, base64.binascii.Error) as e:
        print(f"Error decrypting value: {e}")
        # Handle decryption errors - raise or return placeholder?
        raise ValueError("Decryption failed or data corrupted") from e


def hmac_hash(value: str) -> str:
    """Creates a keyed hash (HMAC-SHA256) of a value for searchable, indexed fields."""
    if not value:
        return ""
    # Use HMAC with the derived key for consistency
    return hmac.new(HMAC_KEY, value.encode('utf-8'), hashlib.sha256).hexdigest()