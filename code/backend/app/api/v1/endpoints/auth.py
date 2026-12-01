from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.common import Message
from app.schemas.user import PasswordChange, UserRead
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentification"])

REFRESH_COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=settings.refresh_token_days * 86400,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
        path=COOKIE_PATH,
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit(settings.login_rate_limit)
def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    access, refresh, expires_in, user = auth_service.login(
        db, email=payload.email, password=payload.password
    )
    _set_refresh_cookie(response, refresh)
    return TokenResponse(
        access_token=access, expires_in=expires_in, user=UserRead.model_validate(user)
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
@limiter.limit(settings.login_rate_limit)
def register(
    request: Request,
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    access, refresh, expires_in, user = auth_service.register(db, payload)
    _set_refresh_cookie(response, refresh)
    return TokenResponse(
        access_token=access, expires_in=expires_in, user=UserRead.model_validate(user)
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request, response: Response, db: Session = Depends(get_db)
) -> TokenResponse:
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session absente.")
    access, new_refresh, expires_in, user = auth_service.refresh_session(db, raw)
    _set_refresh_cookie(response, new_refresh)
    return TokenResponse(
        access_token=access, expires_in=expires_in, user=UserRead.model_validate(user)
    )


@router.post("/logout", response_model=Message)
def logout(
    request: Request, response: Response, db: Session = Depends(get_db)
) -> Message:
    auth_service.logout(db, request.cookies.get(REFRESH_COOKIE))
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)
    return Message(detail="Déconnexion effectuée.")


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(user)


@router.post("/change-password", response_model=Message)
def change_password(
    payload: PasswordChange,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Message:
    """Changement de son propre mot de passe (tous les rôles)."""
    auth_service.change_own_password(
        db, user, payload.current_password, payload.new_password
    )
    return Message(detail="Mot de passe modifié.")
