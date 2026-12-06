from contextlib import asynccontextmanager
from pathlib import Path
import os
import secrets

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.database import create_tables, get_connection
from app.routers import auth, pages, admin, account


APP_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_tables()
    yield


app = FastAPI(lifespan=lifespan)
class ActiveUserMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        user = request.session.get('user')
        if user and isinstance(user, dict):
            conn = get_connection()
            try:
                active = conn.execute('SELECT ativo, foto_perfil IS NOT NULL AS tem_foto FROM users WHERE id = ?', (user.get('id'),)).fetchone()
            finally:
                conn.close()
            if not active or not active['ativo']:
                request.session.pop('user', None)
            else:
                request.session['user'] = {**user, 'tem_foto': bool(active['tem_foto'])}
        return await call_next(request)

app.add_middleware(ActiveUserMiddleware)
app.add_middleware(SessionMiddleware, secret_key=os.environ.get("SESSION_SECRET") or secrets.token_urlsafe(48), same_site="lax")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
app.include_router(pages.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(account.router)
