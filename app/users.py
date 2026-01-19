import uuid
from typing import Optional
from fastapi import Depends, Request
from fastapi_users import BaseUserManager, FastAPIUsers, UUIDIDMixin
from fastapi_users.authentication import (
    AuthenticationBackend,
    BearerTransport,
    JWTStrategy
)
from fastapi_users.db import SQLAlchemyUserDatabase

# Import from your internal modules
from app.DB import User, get_user_db

# Use a strong secret key
SECRET = "qwetmgynopwnhno"

class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    reset_password_token_secret = SECRET
    verification_token_secret = SECRET

    async def on_after_register(self, user: User, request: Optional[Request] = None):
        print(f"🚀 New User Joined: {user.email} (ID: {user.id})")

    async def on_after_forgot_password(self, user: User, token: str, request: Optional[Request] = None):
        print(f"🔑 Password reset requested for: {user.email}")

# --- AUTHENTICATION CONFIGURATION ---

# IMPORTANT: Added a leading slash to 'auth/jwt/login' to ensure
# the frontend always finds the correct path regardless of current URL.
bearer_transport = BearerTransport(tokenUrl="/auth/jwt/login")

def get_jwt_strategy() -> JWTStrategy:
    # Token lives for 1 hour (3600 seconds)
    return JWTStrategy(secret=SECRET, lifetime_seconds=3600)

auth_backend = AuthenticationBackend(
    name="jwt",
    transport=bearer_transport,
    get_strategy=get_jwt_strategy,
)

# --- DEPENDENCIES ---

async def get_user_manager(user_db: SQLAlchemyUserDatabase = Depends(get_user_db)):
    yield UserManager(user_db)

fastapi_users = FastAPIUsers[User, uuid.UUID](
    get_user_manager,
    [auth_backend],
)

# Use this in app.py to protect routes
current_active_user = fastapi_users.current_user(active=True)