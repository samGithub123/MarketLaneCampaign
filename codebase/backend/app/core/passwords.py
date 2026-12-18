"""Password hashing with PBKDF2 from Python's standard library. The password is never stored."""
# Fixed-time comparison, so the check does not leak how much matched
import hmac
# The hashing function
import hashlib
# Random salt
import secrets

# How many times the hash is repeated; more is slower for an attacker
ITERATIONS = 200_000
ALGORITHM = "pbkdf2_sha256"


def hash_password(password: str) -> str:
    """A text that can check the password later but cannot reveal it."""
    # A new random salt, so two users with the same password get different hashes
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    # Everything needed to repeat the calculation, separated by "$"
    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """True if the password matches the stored hash."""
    try:
        # Split the stored text back into its parts
        algorithm, iterations, salt, digest = stored.split("$")
        if algorithm != ALGORITHM:
            return False
        # Hash the attempt in the same way
        attempt = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations))
        # Compare in fixed time
        return hmac.compare_digest(attempt, bytes.fromhex(digest))
    except ValueError:
        # A damaged or unknown format never matches
        return False
