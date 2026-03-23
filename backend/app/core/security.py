import bcrypt
import jwt
from datetime import datetime, timezone, timedelta
from typing import Optional
from .config import settings


def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its hash"""
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))


def create_jwt_token(sub: str, role: str, expires_seconds: Optional[int] = None) -> str:
    """Create a JWT token with role"""
    if expires_seconds is None:
        expires_seconds = settings.JWT_EXPIRES_SECONDS
    
    payload = {
        'sub': sub,
        'role': role,
        'exp': datetime.now(timezone.utc) + timedelta(seconds=expires_seconds),
        'iat': datetime.now(timezone.utc)
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm='HS256')


def decode_jwt_token(token: str) -> Optional[dict]:
    """Decode and verify a JWT token"""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None
