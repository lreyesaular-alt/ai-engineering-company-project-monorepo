from .db import synchronized_auth

from fastapi import APIRouter, Depends

from .dependencies import get_current_user, require_admin
from .models import UserPublic
from .db import get_db


router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserPublic)
def get_my_user(current_user=Depends(get_current_user)):
    return current_user


@router.get("/", response_model=list[UserPublic])
@synchronized_auth
def get_users(current_user=Depends(require_admin)):
    with get_db() as db:
        users = db.all()
        return users
