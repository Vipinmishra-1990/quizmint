from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import crud
from database import get_db
from models import Role, User
from schemas import AssignRoleRequest, RoleOut, UserCreate, UserOut
from security import get_current_user, hash_password, require_roles, user_to_dict

router = APIRouter(prefix="/users", tags=["users"])


def _user_out(user: User) -> dict:
    return user_to_dict(user)


@router.post("/create", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("Super Admin")),
):
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail="Role not found")
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already exists")
    user = User(
        name=payload.name,
        full_name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=payload.is_active,
        can_download=True,
    )
    db.add(user)
    db.flush()
    crud.log_audit(
        db,
        action="users.create",
        entity_type="user",
        entity_id=user.id,
        user=current_user,
        new_value={"email": user.email, "role": role.name},
    )
    db.commit()
    db.refresh(user)
    return _user_out(user)


@router.get("", response_model=List[UserOut])
def list_users(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("Super Admin")),
):
    return [_user_out(user) for user in db.query(User).order_by(User.id).all()]


@router.get("/roles", response_model=List[RoleOut])
def list_roles(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return crud.list_roles(db)


@router.post("/assign-role", response_model=UserOut)
def assign_role(
    payload: AssignRoleRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("Super Admin")),
):
    user = db.query(User).filter(User.id == payload.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail="Role not found")
    old_role = user.role.name if user.role else None
    user.role_id = role.id
    crud.log_audit(
        db,
        action="users.assign_role",
        entity_type="user",
        entity_id=user.id,
        user=current_user,
        old_value={"role": old_role},
        new_value={"role": role.name},
    )
    db.commit()
    db.refresh(user)
    return _user_out(user)
