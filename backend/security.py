"""
security.py
-----------
Small RBAC/auth layer for QuizMint.

The project intentionally avoids extra auth dependencies. Passwords are stored
with PBKDF2-HMAC-SHA256, and API tokens are signed with HMAC so they can be
validated without a session table.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

from fastapi import Depends, HTTPException, Request
from sqlalchemy import or_
from sqlalchemy.orm import Session

from database import get_db
from models import Permission, Role, RolePermission, User

SECRET_KEY = os.getenv("QUIZMINT_SECRET_KEY", "quizmint-local-development-secret")
TOKEN_TTL_HOURS = 12

ROLE_NAMES = [
    "Super Admin",
    "Content Manager",
    "Author",
    "Reviewer",
    "QA Lead",
    "Viewer",
]

PERMISSIONS_BY_ROLE = {
    "Super Admin": {
        "users.manage",
        "roles.assign",
        "questions.create",
        "questions.upload",
        "questions.edit_all",
        "questions.delete",
        "workflow.assign",
        "workflow.review",
        "workflow.final_submit",
        "workflow.unlock",
        "reports.export",
        "logs.view",
        "dashboard.view",
    },
    "Content Manager": {
        "questions.upload",
        "questions.view_workflow",
        "workflow.assign",
        "reports.export",
        "dashboard.view",
    },
    "Author": {
        "questions.create",
        "questions.upload",
        "questions.edit_own",
        "workflow.submit_for_review",
    },
    "Reviewer": {
        "questions.view_assigned",
        "workflow.review",
    },
    "QA Lead": {
        "questions.view_approved",
        "workflow.final_submit",
        "workflow.send_back",
        "dashboard.view",
    },
    "Viewer": {
        "questions.read",
    },
}

DEMO_USERS = [
    ("QuizMint Admin", "admin@quizmint.local", "Admin@123", "Super Admin"),
    ("Content Manager", "manager@quizmint.local", "QuizMint@123", "Content Manager"),
    ("Question Author", "author@quizmint.local", "QuizMint@123", "Author"),
    ("Question Reviewer", "reviewer@quizmint.local", "QuizMint@123", "Reviewer"),
    ("QA Lead", "qa@quizmint.local", "QuizMint@123", "QA Lead"),
    ("Read Only Viewer", "viewer@quizmint.local", "QuizMint@123", "Viewer"),
]


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, salt, expected = password_hash.split("$", 2)
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000)
    return hmac.compare_digest(digest.hex(), expected)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: User) -> str:
    payload = {
        "sub": user.id,
        "email": user.email,
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=TOKEN_TTL_HOURS)).timestamp()),
    }
    payload_text = _b64(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(SECRET_KEY.encode("utf-8"), payload_text.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_text}.{_b64(signature)}"


def decode_access_token(token: str) -> dict:
    try:
        payload_text, signature = token.split(".", 1)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid auth token")
    expected = hmac.new(SECRET_KEY.encode("utf-8"), payload_text.encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(_b64(expected), signature):
        raise HTTPException(status_code=401, detail="Invalid auth token")
    payload = json.loads(_unb64(payload_text))
    if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
        raise HTTPException(status_code=401, detail="Auth token expired")
    return payload


def _role_name(user: User) -> str:
    return user.role.name if user.role else "Viewer"


def user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name or user.full_name,
        "email": user.email,
        "role_id": user.role_id,
        "role_name": _role_name(user),
        "is_active": user.is_active,
        "created_at": user.created_at,
    }


def has_role(user: User, roles: Iterable[str]) -> bool:
    return _role_name(user) in set(roles)


def ensure_security_seed(db: Session) -> None:
    roles_by_name = {}
    for role_name in ROLE_NAMES:
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(name=role_name)
            db.add(role)
            db.flush()
        roles_by_name[role_name] = role

    permissions_by_name = {}
    for permissions in PERMISSIONS_BY_ROLE.values():
        for permission_name in permissions:
            permission = (
                db.query(Permission)
                .filter(or_(Permission.name == permission_name, Permission.code == permission_name))
                .first()
            )
            if not permission:
                permission = Permission(name=permission_name, code=permission_name, description=permission_name)
                db.add(permission)
                db.flush()
            elif not permission.name:
                permission.name = permission_name
            if not permission.code:
                permission.code = permission_name
            permissions_by_name[permission_name] = permission

    for role_name, permission_names in PERMISSIONS_BY_ROLE.items():
        role = roles_by_name[role_name]
        for permission_name in permission_names:
            permission = permissions_by_name[permission_name]
            existing = (
                db.query(RolePermission)
                .filter(RolePermission.role_id == role.id, RolePermission.permission_id == permission.id)
                .first()
            )
            if not existing:
                db.add(RolePermission(role_id=role.id, permission_id=permission.id))

    for name, email, password, role_name in DEMO_USERS:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            db.add(
                User(
                    name=name,
                    full_name=name,
                    email=email,
                    password_hash=hash_password(password),
                    role_id=roles_by_name[role_name].id,
                    is_active=True,
                    can_download=True,
                )
            )
        elif email.endswith("@quizmint.local"):
            user.name = name
            user.full_name = name
            user.password_hash = hash_password(password)
            user.role_id = roles_by_name[role_name].id
            user.is_active = True
            user.can_download = True

    db.commit()


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("Authorization", "")
    token = auth.removeprefix("Bearer ").strip() if auth.startswith("Bearer ") else ""

    user = None
    if token:
        payload = decode_access_token(token)
        user = db.query(User).filter(User.id == payload["sub"]).first()
    else:
        email = request.headers.get("X-User-Email")
        if not email:
            raise HTTPException(status_code=401, detail="Login is required")
        user = db.query(User).filter(User.email == email).first()

    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Active user is required")
    return user


def require_roles(*roles: str):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if not has_role(user, roles):
            raise HTTPException(status_code=403, detail=f"Requires one of: {', '.join(roles)}")
        return user

    return dependency


def require_any_role(user: User, roles: Iterable[str]) -> None:
    if not has_role(user, roles):
        raise HTTPException(status_code=403, detail=f"Requires one of: {', '.join(roles)}")


def role_name(user: User) -> str:
    return _role_name(user)
