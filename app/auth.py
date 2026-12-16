from fastapi import Request, HTTPException, status


def get_current_user(request: Request):
    user = request.session.get("user")
    if not user:
        return None
    return user


def require_login(request: Request):
    user = get_current_user(request)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_303_SEE_OTHER,
            headers={"Location": "/login"},
        )
    return user


def require_roles(request: Request, allowed_roles: list[str]):
    user = require_login(request)
    if user["role"] not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for your role.",
        )
    return user
