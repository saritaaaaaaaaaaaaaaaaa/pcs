from pathlib import Path
import secrets
import subprocess

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.database import get_connection
from app.repositories.recipe_repository import get_categories, get_recipe_by_id
from app.routers.admin import update_recipe_data
from app.utils.security import hash_password, verify_password

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / 'templates')


def current_user(request):
    return request.session.get('user')


def csrf_token(request):
    return request.session.setdefault('account_csrf', secrets.token_urlsafe(32))


def require_user(request, token):
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail='Entre na sua conta.')
    if not token or not secrets.compare_digest(request.session.get('account_csrf', ''), token):
        raise HTTPException(status_code=403, detail='Sessão inválida. Recarregue a página.')
    return user


def login_redirect(path):
    return RedirectResponse('/login?next=' + path, status_code=303)


@router.get('/painel', name='account_profile')
def profile(request: Request):
    user = current_user(request)
    if not user:
        return login_redirect('/painel')
    conn = get_connection()
    try:
        profile_data = conn.execute('SELECT id,nome,email,telefone,data_nascimento,nivel,foto_perfil IS NOT NULL AS tem_foto FROM users WHERE id=? AND ativo=1', (user['id'],)).fetchone()
    finally:
        conn.close()
    if not profile_data:
        request.session.pop('user', None)
        return login_redirect('/painel')
    return templates.TemplateResponse(request=request, name='account_profile.html', context={'user': user, 'profile': profile_data, 'csrf': csrf_token(request)})


@router.post('/painel/perfil', name='account_update')
def update_profile(request: Request, csrf: str = Form(...), nome: str = Form(...), telefone: str = Form(''), data_nascimento: str = Form(...), nivel: str = Form('')):
    user = require_user(request, csrf)
    if not nome.strip() or len(nome) > 150 or len(telefone) > 50:
        raise HTTPException(status_code=422, detail='Informe dados válidos.')
    from datetime import date
    try:
        date.fromisoformat(data_nascimento)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail='Data de nascimento inválida.') from exc
    conn = get_connection()
    try:
        current = conn.execute('SELECT nivel FROM users WHERE id=? AND ativo=1', (user['id'],)).fetchone()
        if not current:
            raise HTTPException(status_code=403, detail='Conta inativa.')
        if current['nivel'] == 'admin':
            nivel = 'admin'
        elif nivel not in ('iniciante','intermediario','avancado'):
            raise HTTPException(status_code=422, detail='Nível inválido.')
        conn.execute('UPDATE users SET nome=?, telefone=?, data_nascimento=?, nivel=? WHERE id=? AND ativo=1', (nome.strip(), telefone.strip() or None, data_nascimento, nivel, user['id']))
        conn.commit()
    finally:
        conn.close()
    request.session['user'] = {**user, 'nome': nome.strip()}
    return RedirectResponse('/painel?salvo=1', status_code=303)


@router.post('/painel/senha', name='account_password')
def change_password(request: Request, csrf: str = Form(...), senha_atual: str = Form(...), nova_senha: str = Form(...), confirmar_senha: str = Form(...)):
    user = require_user(request, csrf)
    if not nova_senha or nova_senha != confirmar_senha:
        return RedirectResponse('/painel?senha=confirmacao#senha', status_code=303)
    conn = get_connection()
    try:
        row = conn.execute('SELECT senha_hash FROM users WHERE id=? AND ativo=1', (user['id'],)).fetchone()
        if not row or not verify_password(senha_atual, row['senha_hash']):
            return RedirectResponse('/painel?senha=incorreta#senha', status_code=303)
        conn.execute('UPDATE users SET senha_hash=? WHERE id=? AND ativo=1', (hash_password(nova_senha), user['id']))
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse('/painel?senha=salva#senha', status_code=303)


@router.get('/painel/receitas', name='account_recipes')
def recipes(request: Request, titulo: str = '', status: str = ''):
    user = current_user(request)
    if not user:
        return login_redirect('/painel/receitas')
    if status not in ('', 'pendente', 'aprovada', 'reprovada'):
        raise HTTPException(status_code=422, detail='Status inválido.')
    conn = get_connection()
    try:
        rows = conn.execute("SELECT r.id,r.titulo,r.imagem,r.status,r.criado_em,c.nome categoria FROM receitas r LEFT JOIN categorias c ON c.id=r.categoria_id WHERE r.usuario_id=? AND r.titulo LIKE ? AND (?='' OR r.status=?) ORDER BY r.criado_em DESC,r.id DESC", (user['id'], f'%{titulo.strip()}%',status,status)).fetchall()
    finally:
        conn.close()
    return templates.TemplateResponse(request=request, name='account_recipes.html', context={'user': user, 'recipes': rows, 'titulo': titulo, 'status': status})


@router.get('/painel/receitas/{recipe_id}', name='account_recipe_detail')
def recipe_detail(request: Request, recipe_id: int):
    user = current_user(request)
    if not user:
        return login_redirect('/painel/receitas')
    data = get_recipe_by_id(recipe_id)
    if not data or data['recipe']['usuario_id'] != user['id'] or data['recipe']['status'] == 'reprovada':
        raise HTTPException(status_code=404, detail='Receita não encontrada.')
    return templates.TemplateResponse(request=request, name='account_recipe.html', context={'user': user, 'recipe_data': data, 'categories': get_categories(), 'csrf': csrf_token(request)})


@router.post('/painel/receitas/{recipe_id}', name='account_recipe_update')
def recipe_update(request: Request, recipe_id: int, csrf: str = Form(...), titulo: str = Form(...), descricao: str = Form(''), tempo_preparo: str = Form(''), dificuldade: str = Form(''), categoria_id: str = Form(''), ingredientes: str = Form(''), passos: str = Form(''), imagens_existentes: str = Form(''), imagens: list[UploadFile] = File([])):
    user = require_user(request, csrf)
    update_recipe_data(recipe_id, titulo, descricao, tempo_preparo, dificuldade, categoria_id, str(user['id']), '', ingredientes, passos, imagens_existentes, imagens, owner_id=user['id'])
    return RedirectResponse(f'/painel/receitas/{recipe_id}?enviada=1', status_code=303)


@router.get('/painel/favoritos', name='account_favorites')
def favorites(request: Request):
    user = current_user(request)
    if not user:
        return login_redirect('/painel/favoritos')
    conn = get_connection()
    try:
        rows = conn.execute("SELECT r.id,r.titulo,r.imagem,r.tempo_preparo,r.dificuldade,r.status,c.nome categoria_nome FROM favoritos f JOIN receitas r ON r.id=f.receita_id LEFT JOIN categorias c ON c.id=r.categoria_id WHERE f.usuario_id=? ORDER BY f.criado_em DESC,f.id DESC", (user['id'],)).fetchall()
    finally:
        conn.close()
    return templates.TemplateResponse(request=request, name='account_favorites.html', context={'user': user, 'recipes': rows, 'csrf': csrf_token(request)})


@router.post('/receita/{recipe_id}/favorito', name='account_favorite')
def favorite(request: Request, recipe_id: int, csrf: str = Form(...), acao: str = Form(...), origem: str = Form('receita')):
    user = require_user(request, csrf)
    if acao not in ('adicionar', 'remover'):
        raise HTTPException(status_code=422, detail='Ação inválida.')
    conn = get_connection()
    try:
        if acao == 'adicionar':
            exists = conn.execute("SELECT 1 FROM receitas WHERE id=? AND status='aprovada'", (recipe_id,)).fetchone()
            if not exists:
                raise HTTPException(status_code=404, detail='Receita não encontrada.')
            conn.execute('INSERT OR IGNORE INTO favoritos (usuario_id,receita_id) VALUES (?,?)', (user['id'], recipe_id))
        else:
            conn.execute('DELETE FROM favoritos WHERE usuario_id=? AND receita_id=?', (user['id'], recipe_id))
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse('/painel/favoritos' if origem == 'favoritos' else f'/receita/{recipe_id}', status_code=303)


@router.get('/usuarios/{user_id}/foto', name='user_photo')
def user_photo(user_id: int):
    conn = get_connection()
    try:
        row = conn.execute('SELECT foto_perfil FROM users WHERE id=?', (user_id,)).fetchone()
    finally:
        conn.close()
    if not row or row['foto_perfil'] is None:
        raise HTTPException(status_code=404, detail='Foto não encontrada.')
    return Response(content=row['foto_perfil'], media_type='image/jpeg', headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})


@router.post('/painel/foto', name='account_photo_update')
def update_photo(request: Request, csrf: str = Form(...), foto: UploadFile = File(...)):
    user = require_user(request, csrf)
    data = foto.file.read(5 * 1024 * 1024 + 1)
    if not data or len(data) > 5 * 1024 * 1024:
        return RedirectResponse('/painel?foto=tamanho#foto-perfil', status_code=303)
    if data.startswith(b'\xff\xd8\xff'):
        image_format = 'jpeg'
    elif data.startswith(b'\x89PNG\r\n\x1a\n'):
        image_format = 'png'
    elif data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        image_format = 'webp'
    else:
        return RedirectResponse('/painel?foto=formato#foto-perfil', status_code=303)
    try:
        result = subprocess.run(['magick', '-limit', 'memory', '128MiB', '-limit', 'map', '256MiB', '-limit', 'disk', '0', '-limit', 'area', '16MP', f'{image_format}:-[0]', '-auto-orient', '-thumbnail', '512x512^', '-gravity', 'center', '-extent', '512x512', '-background', 'white', '-alpha', 'remove', '-strip', '-quality', '85', 'jpeg:-'], input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15, check=True)
    except (OSError, subprocess.SubprocessError):
        return RedirectResponse('/painel?foto=invalida#foto-perfil', status_code=303)
    if not result.stdout.startswith(b'\xff\xd8\xff') or len(result.stdout) > 3 * 1024 * 1024:
        return RedirectResponse('/painel?foto=invalida#foto-perfil', status_code=303)
    conn = get_connection()
    try:
        updated = conn.execute('UPDATE users SET foto_perfil=? WHERE id=? AND ativo=1', (result.stdout, user['id']))
        if not updated.rowcount:
            raise HTTPException(status_code=403, detail='Conta inativa.')
        conn.commit()
    finally:
        conn.close()
    request.session['user'] = {**user, 'tem_foto': True}
    return RedirectResponse('/painel?foto=salva#foto-perfil', status_code=303)


@router.post('/painel/foto/remover', name='account_photo_remove')
def remove_photo(request: Request, csrf: str = Form(...)):
    user = require_user(request, csrf)
    conn = get_connection()
    try:
        conn.execute('UPDATE users SET foto_perfil=NULL WHERE id=? AND ativo=1', (user['id'],))
        conn.commit()
    finally:
        conn.close()
    request.session['user'] = {**user, 'tem_foto': False}
    return RedirectResponse('/painel?foto=removida#foto-perfil', status_code=303)
