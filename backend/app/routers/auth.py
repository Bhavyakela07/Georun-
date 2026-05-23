"""
Authentication and user profile router for TerraRun.

Provides endpoints for user registration, login, profile retrieval,
and profile updates with OAuth2 password-based authentication.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.user import (
    Token,
    UserLogin,
    UserProfile,
    UserProfileUpdate,
    UserRegister,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=Token,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(
    payload: UserRegister,
    db: AsyncSession = Depends(get_db),
) -> Token:
    """Create a new user account.

    Validates that the username and email are unique, hashes the password,
    persists the user, and returns a JWT access token.

    Args:
        payload: Registration data containing username, email, and password.
        db: Async database session.

    Returns:
        JWT access token for the newly created user.

    Raises:
        HTTPException 409: If the username or email is already taken.
    """
    # Check username uniqueness
    result = await db.execute(
        select(User).where(User.username == payload.username)
    )
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already taken",
        )

    # Check email uniqueness
    result = await db.execute(
        select(User).where(User.email == payload.email)
    )
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    # Create user
    hashed = hash_password(payload.password)
    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=hashed,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(data={"sub": str(user.id)})
    return Token(access_token=access_token, token_type="bearer")


@router.post(
    "/login",
    response_model=Token,
    summary="Login with username and password",
)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Token:
    """Authenticate a user and return a JWT access token.

    Uses the standard OAuth2 password request form (username + password).

    Args:
        form_data: OAuth2 form containing username and password fields.
        db: Async database session.

    Returns:
        JWT access token on successful authentication.

    Raises:
        HTTPException 401: If the credentials are invalid.
    """
    result = await db.execute(
        select(User).where(User.username == form_data.username)
    )
    user = result.scalar_one_or_none()

    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": str(user.id)})
    return Token(access_token=access_token, token_type="bearer")


@router.get(
    "/me",
    response_model=UserProfile,
    summary="Get current user profile",
)
async def get_me(
    current_user: User = Depends(get_current_user),
) -> UserProfile:
    """Return the authenticated user's full profile.

    Args:
        current_user: The authenticated user (injected via dependency).

    Returns:
        The user's profile data.
    """
    return UserProfile.model_validate(current_user)


@router.put(
    "/profile",
    response_model=UserProfile,
    summary="Update current user profile",
)
async def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserProfile:
    """Update the authenticated user's profile fields.

    Only fields that are explicitly provided (not None) will be updated.

    Args:
        payload: Profile fields to update.
        current_user: The authenticated user (injected via dependency).
        db: Async database session.

    Returns:
        The updated user profile.
    """
    update_data = payload.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(current_user, field, value)

    db.add(current_user)
    await db.commit()
    await db.refresh(current_user)

    return UserProfile.model_validate(current_user)
