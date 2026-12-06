from pathlib import Path
from urllib.parse import urlencode
import secrets
import sqlite3
import shutil
from uuid import uuid4

from fastapi import APIRouter, Form, Request, HTTPException, File, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.database import get_connection
from app.repositories.recipe_repository import get_categories, get_difficulties, get_recipe_by_id
from app.utils.security import verify_password, hash_password

router = APIRouter(prefix='/admin')
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / 'templates')
UPLOAD_ROOT = Path(__file__).resolve().parent.parent / 'static' / 'uploads' / 'recipes'


def csrf_token(request):
    return request.session.setdefault('admin_csrf', secrets.token_urlsafe(32))


def require_admin(request, token):
    if not admin_user(request):
        raise HTTPException(status_code=403, detail='Acesso administrativo necessário.')
    if not token or not secrets.compare_digest(request.session.get('admin_csrf', ''), token):
        raise HTTPException(status_code=403, detail='Sessão inválida. Recarregue a página.')


def admin_user(request):
    user_id = request.session.get('admin_id')
    if not user_id:
        return None
    conn = get_connection()
    try:
        return conn.execute("SELECT id, nome, email, foto_perfil IS NOT NULL AS tem_foto, (SELECT COUNT(*) FROM receitas WHERE status = 'pendente') AS pendentes FROM users WHERE id = ? AND ativo = 1 AND LOWER(TRIM(nivel)) = 'admin'", (user_id,)).fetchone()
    finally:
        conn.close()


@router.get('', name='admin_login')
def login_page(request: Request):
    if admin_user(request):
        return RedirectResponse('/admin/inicio', status_code=303)
    return templates.TemplateResponse(request=request, name='admin_login.html', context={'error': request.query_params.get('erro')})


@router.post('', name='admin_auth')
def login(request: Request, identificador: str = Form(...), senha: str = Form(...)):
    conn = get_connection()
    try:
        candidates = conn.execute("SELECT id, nome, email, senha_hash FROM users WHERE ativo = 1 AND LOWER(TRIM(nivel)) = 'admin' AND (LOWER(email) = LOWER(?) OR LOWER(nome) = LOWER(?))", (identificador.strip(), identificador.strip())).fetchall()
    finally:
        conn.close()
    matches = [candidate for candidate in candidates if verify_password(senha, candidate['senha_hash'])]
    if len(matches) != 1:
        return RedirectResponse('/admin?erro=1', status_code=303)
    request.session.clear()
    request.session['admin_id'] = matches[0]['id']
    return RedirectResponse('/admin/inicio', status_code=303)


@router.post('/sair', name='admin_logout')
def logout(request: Request):
    request.session.pop('admin_id', None)
    return RedirectResponse('/admin', status_code=303)


@router.get('/inicio', name='admin_home')
def home(request: Request, titulo: str = '', categoria_id: str = '', dificuldade: str = '', autor_id: str = '', autor_nome: str = '', autor_email: str = '', data_publicacao: str = '', status_receita: str = '', usuario_id: str = '', usuario_nome: str = '', usuario_email: str = '', usuario_nivel: str = '', usuario_status: str = '', pesquisa: str = '', pagina: int = 1):
    admin = admin_user(request)
    if not admin:
        return RedirectResponse('/admin', status_code=303)
    recipe_clauses, recipe_params = [], []
    for value, clause, fuzzy in [(titulo, 'r.titulo LIKE ?', True), (categoria_id, 'r.categoria_id = ?', False), (dificuldade, 'LOWER(r.dificuldade) = LOWER(?)', False), (autor_id, 'u.id = ?', False), (autor_nome, 'u.nome LIKE ?', True), (autor_email, 'u.email LIKE ?', True), (data_publicacao, 'date(r.criado_em) = date(?)', False), (status_receita, 'r.status = ?', False)]:
        if value.strip():
            recipe_clauses.append(clause)
            recipe_params.append(f'%{value.strip()}%' if fuzzy else value.strip())
    user_clauses, user_params = [], []
    for value, clause, fuzzy in [(usuario_id, 'u.id = ?', False), (usuario_nome, 'u.nome LIKE ?', True), (usuario_email, 'u.email LIKE ?', True), (usuario_nivel, 'u.nivel = ?', False), (usuario_status, 'u.ativo = ?', False)]:
        if value.strip():
            user_clauses.append(clause)
            user_params.append(f'%{value.strip()}%' if fuzzy else value.strip())
    where_recipes = ' WHERE ' + ' AND '.join(recipe_clauses) if recipe_clauses else ''
    where_users = ' WHERE ' + ' AND '.join(user_clauses) if user_clauses else ''
    pagina = max(1, pagina)
    offset = (pagina - 1) * 10
    recipes, users = [], []
    conn = get_connection()
    try:
        if pesquisa == 'receitas':
            recipes = conn.execute('''SELECT r.id, r.titulo, r.imagem, r.dificuldade, r.tempo_preparo, r.criado_em, r.status, c.nome categoria, u.id autor_id, u.nome autor_nome, u.email autor_email, u.foto_perfil IS NOT NULL AS autor_tem_foto FROM receitas r LEFT JOIN categorias c ON c.id=r.categoria_id LEFT JOIN users u ON u.id=r.usuario_id''' + where_recipes + ' ORDER BY r.criado_em DESC, r.id DESC LIMIT 11 OFFSET ?', (*recipe_params, offset)).fetchall()
        elif pesquisa == 'usuarios':
            users = conn.execute('SELECT u.id, u.nome, u.email, u.nivel, u.ativo, u.foto_perfil IS NOT NULL AS tem_foto, (SELECT COUNT(*) FROM receitas r WHERE r.usuario_id=u.id) total_receitas FROM users u' + where_users + ' ORDER BY u.nome COLLATE NOCASE, u.id LIMIT 11 OFFSET ?', (*user_params, offset)).fetchall()
    finally:
        conn.close()
    params = dict(request.query_params)
    params['pesquisa'] = pesquisa
    def page_url(number):
        return '/admin/inicio?' + urlencode({**params, 'pagina': number}) + '#' + pesquisa
    items = recipes if pesquisa == 'receitas' else users
    return templates.TemplateResponse(request=request, name='admin_home.html', context={'admin': admin, 'recipes': recipes[:10], 'users': users[:10], 'categories': get_categories(), 'difficulties': get_difficulties(include_unpublished=True), 'filters': dict(request.query_params), 'pesquisa': pesquisa, 'pagina': pagina, 'has_next': len(items) > 10, 'previous_url': page_url(pagina - 1), 'next_url': page_url(pagina + 1)})


@router.get('/receitas/{recipe_id}', name='admin_recipe_detail')
def recipe_detail(request: Request, recipe_id: int):
    admin = admin_user(request)
    if not admin:
        return RedirectResponse('/admin', status_code=303)
    recipe_data = get_recipe_by_id(recipe_id)
    return templates.TemplateResponse(request=request, name='admin_recipe.html', context={'admin': admin, 'recipe_data': recipe_data, 'categories': get_categories(), 'csrf': csrf_token(request)}, status_code=200 if recipe_data else 404)


@router.get('/usuarios/{user_id}', name='admin_user_detail')
def user_detail(request: Request, user_id: int, comentario: str = '', receita: str = '', nota: str = ''):
    admin = admin_user(request)
    if not admin:
        return RedirectResponse('/admin', status_code=303)
    conn = get_connection()
    try:
        user = conn.execute('SELECT id, nome, email, telefone, data_nascimento, nivel, ativo, foto_perfil IS NOT NULL AS tem_foto FROM users WHERE id = ?', (user_id,)).fetchone()
        recipes = conn.execute('SELECT id, titulo, criado_em FROM receitas WHERE usuario_id = ? ORDER BY criado_em DESC', (user_id,)).fetchall()
        clauses, params = ['a.usuario_id = ?'], [user_id]
        for value, clause, fuzzy in [(comentario, 'a.comentario LIKE ?', True), (receita, 'r.titulo LIKE ?', True), (nota, 'a.nota = ?', False)]:
            if value.strip():
                clauses.append(clause)
                params.append(f'%{value.strip()}%' if fuzzy else value.strip())
        reviews = conn.execute('SELECT a.id, a.nota, a.comentario, a.criado_em, r.id receita_id, r.titulo FROM avaliacoes a JOIN receitas r ON r.id = a.receita_id WHERE ' + ' AND '.join(clauses) + ' ORDER BY a.criado_em DESC, a.id DESC', params).fetchall()
    finally:
        conn.close()
    return templates.TemplateResponse(request=request, name='admin_user.html', context={'admin': admin, 'profile': user, 'recipes': recipes, 'reviews': reviews, 'filters': {'comentario': comentario, 'receita': receita, 'nota': nota}, 'csrf': csrf_token(request)}, status_code=200 if user else 404)


@router.post('/usuarios/{user_id}/editar', name='admin_user_edit')
def edit_user(request: Request, user_id: int, csrf: str = Form(...), nome: str = Form(...), email: str = Form(...), telefone: str = Form(''), data_nascimento: str = Form(''), nivel: str = Form(...), senha: str = Form('')):
    require_admin(request, csrf)
    if not nome.strip() or not email.strip() or '@' not in email or nivel not in {'admin', 'iniciante', 'intermediario', 'avancado'}:
        raise HTTPException(status_code=422, detail='Informe nome, e-mail e nível válidos.')
    conn = get_connection()
    try:
        try:
            fields = [nome.strip(), email.strip(), telefone.strip() or None, data_nascimento, nivel]
            query = 'UPDATE users SET nome=?, email=?, telefone=?, data_nascimento=?, nivel=?'
            if senha:
                query += ', senha_hash=?'
                fields.append(hash_password(senha))
            result = conn.execute(query + ' WHERE id=?', (*fields, user_id))
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail='Usuário não encontrado.')
            conn.commit()
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail='Este e-mail já está cadastrado.') from exc
    finally:
        conn.close()
    return RedirectResponse(f'/admin/usuarios/{user_id}?salvo=1', status_code=303)


@router.post('/usuarios/{user_id}/desativar', name='admin_user_disable')
def disable_user(request: Request, user_id: int, csrf: str = Form(...)):
    require_admin(request, csrf)
    conn = get_connection()
    try:
        result = conn.execute('UPDATE users SET ativo = 0 WHERE id = ?', (user_id,))
        if not result.rowcount:
            raise HTTPException(status_code=404, detail='Usuário não encontrado.')
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse('/admin/inicio?pesquisa=usuarios#usuarios' if user_id == request.session.get('admin_id') else f'/admin/usuarios/{user_id}?desativado=1', status_code=303)


@router.post('/receitas/{recipe_id}/editar', name='admin_recipe_edit')
def edit_recipe(request: Request, recipe_id: int, csrf: str = Form(...), titulo: str = Form(...), descricao: str = Form(''), tempo_preparo: str = Form(''), dificuldade: str = Form(''), categoria_id: str = Form(''), usuario_id: str = Form(''), criado_em: str = Form(''), ingredientes: str = Form(''), passos: str = Form(''), imagens_existentes: str = Form(''), imagens: list[UploadFile] = File([])):
    require_admin(request, csrf)
    update_recipe_data(recipe_id, titulo, descricao, tempo_preparo, dificuldade, categoria_id, usuario_id, criado_em, ingredientes, passos, imagens_existentes, imagens)
    return RedirectResponse(f'/admin/receitas/{recipe_id}?salvo=1', status_code=303)


def update_recipe_data(recipe_id, titulo, descricao, tempo_preparo, dificuldade, categoria_id, usuario_id, criado_em, ingredientes, passos, imagens_existentes, imagens, owner_id=None):
    from datetime import datetime
    if not titulo.strip() or len(titulo.strip()) > 150 or len(tempo_preparo) > 50 or len(dificuldade) > 50:
        raise HTTPException(status_code=422, detail='Informe título, tempo e dificuldade válidos.')
    if (categoria_id and not categoria_id.isdigit()) or (usuario_id and not usuario_id.isdigit()):
        raise HTTPException(status_code=422, detail='Categoria ou autor inválido.')
    try:
        created_at = datetime.fromisoformat(criado_em).strftime('%Y-%m-%d %H:%M:%S') if criado_em else None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail='Data de publicação inválida.') from exc
    ingredient_rows = []
    for line in ingredientes.splitlines():
        if line.strip():
            name, _, quantity = line.partition('|')
            if not name.strip() or len(name.strip()) > 100 or len(quantity.strip()) > 50:
                raise HTTPException(status_code=422, detail='Ingrediente ou quantidade inválidos.')
            ingredient_rows.append((name.strip(), quantity.strip() or None))
    steps = [line.strip() for line in passos.splitlines() if line.strip()]
    if not ingredient_rows or not steps:
        raise HTTPException(status_code=422, detail='Informe ao menos um ingrediente e um passo.')
    paths = [line.strip() for line in imagens_existentes.splitlines() if line.strip()]
    uploads = [file for file in imagens if file and file.filename]
    if len(paths) + len(uploads) > 6:
        raise HTTPException(status_code=422, detail='A receita pode ter até 6 imagens.')
    conn = get_connection()
    written = []
    try:
        conn.execute('BEGIN IMMEDIATE')
        existing = conn.execute('SELECT imagem, usuario_id, status FROM receitas WHERE id=?', (recipe_id,)).fetchone()
        if not existing or (owner_id is not None and (existing['usuario_id'] != owner_id or existing['status'] == 'reprovada')):
            raise HTTPException(status_code=404, detail='Receita não encontrada.')
        if owner_id is not None:
            usuario_id = str(owner_id)
            created_at = None
        known_paths = {r['caminho'] for r in conn.execute('SELECT caminho FROM receita_imagens WHERE receita_id=?', (recipe_id,))}
        if existing['imagem']:
            known_paths.add(existing['imagem'])
        if any(path not in known_paths and not path.startswith(('https://', 'http://')) for path in paths):
            raise HTTPException(status_code=422, detail='Use apenas imagens existentes ou URLs HTTP/HTTPS.')
        if categoria_id and not conn.execute('SELECT 1 FROM categorias WHERE id=?', (categoria_id,)).fetchone():
            raise HTTPException(status_code=422, detail='Categoria inexistente.')
        if usuario_id and not conn.execute('SELECT 1 FROM users WHERE id=?', (usuario_id,)).fetchone():
            raise HTTPException(status_code=422, detail='Usuário inexistente.')
        for upload in uploads:
            data = upload.file.read(5 * 1024 * 1024 + 1)
            if not data or len(data) > 5 * 1024 * 1024:
                raise HTTPException(status_code=422, detail='Cada imagem deve ter até 5 MB.')
            if data.startswith(b'\xff\xd8\xff'): ext = '.jpg'
            elif data.startswith(b'\x89PNG\r\n\x1a\n'): ext = '.png'
            elif data.startswith(b'RIFF') and data[8:12] == b'WEBP': ext = '.webp'
            else: raise HTTPException(status_code=422, detail='Use imagens JPG, PNG ou WEBP.')
            directory = UPLOAD_ROOT / str(recipe_id)
            directory.mkdir(parents=True, exist_ok=True)
            filename = uuid4().hex + ext
            dest = directory / filename
            dest.write_bytes(data)
            written.append(dest)
            paths.append(f'/static/uploads/recipes/{recipe_id}/{filename}')
        conn.execute('UPDATE receitas SET titulo=?, descricao=?, tempo_preparo=?, dificuldade=?, categoria_id=?, usuario_id=?, criado_em=COALESCE(?, criado_em), imagem=? WHERE id=?', (titulo.strip(), descricao.strip() or None, tempo_preparo.strip() or None, dificuldade.strip() or None, int(categoria_id) if categoria_id else None, int(usuario_id) if usuario_id else None, created_at, paths[0] if paths else None, recipe_id))
        if owner_id is not None:
            conn.execute("UPDATE receitas SET status='pendente' WHERE id=?", (recipe_id,))
        conn.execute('DELETE FROM ingredientes WHERE receita_id=?', (recipe_id,))
        conn.executemany('INSERT INTO ingredientes (receita_id,nome,quantidade) VALUES (?,?,?)', [(recipe_id, name, quantity) for name, quantity in ingredient_rows])
        conn.execute('DELETE FROM preparo WHERE receita_id=?', (recipe_id,))
        conn.executemany('INSERT INTO preparo (receita_id,passo_numero,descricao) VALUES (?,?,?)', [(recipe_id, i, step) for i, step in enumerate(steps, 1)])
        conn.execute('DELETE FROM receita_imagens WHERE receita_id=?', (recipe_id,))
        conn.executemany('INSERT INTO receita_imagens (receita_id,caminho,ordem) VALUES (?,?,?)', [(recipe_id, path, i) for i, path in enumerate(paths, 1)])
        conn.commit()
    except Exception:
        conn.rollback()
        for path in written:
            path.unlink(missing_ok=True)
        raise
    finally:
        conn.close()


@router.post('/receitas/{recipe_id}/excluir', name='admin_recipe_delete')
def delete_recipe(request: Request, recipe_id: int, csrf: str = Form(...)):
    require_admin(request, csrf)
    conn = get_connection()
    try:
        result = conn.execute('DELETE FROM receitas WHERE id = ?', (recipe_id,))
        if not result.rowcount:
            raise HTTPException(status_code=404, detail='Receita não encontrada.')
        conn.commit()
    finally:
        conn.close()
    directory = UPLOAD_ROOT / str(recipe_id)
    if directory.is_dir() and not directory.is_symlink():
        shutil.rmtree(directory, ignore_errors=True)
    return RedirectResponse('/admin/inicio?pesquisa=receitas#receitas', status_code=303)


@router.get('/aprovacoes', name='admin_approvals')
def approvals(request: Request, titulo: str = '', categoria_id: str = '', dificuldade: str = '', autor_id: str = '', autor_nome: str = '', autor_email: str = '', data_de: str = '', data_ate: str = '', pagina: int = 1):
    admin = admin_user(request)
    if not admin:
        return RedirectResponse('/admin', status_code=303)
    clauses, params = ["r.status = 'pendente'"], []
    for value, clause, fuzzy in [(titulo, 'r.titulo LIKE ?', True), (categoria_id, 'r.categoria_id = ?', False), (dificuldade, 'LOWER(r.dificuldade) = LOWER(?)', False), (autor_id, 'u.id = ?', False), (autor_nome, 'u.nome LIKE ?', True), (autor_email, 'u.email LIKE ?', True), (data_de, 'date(r.criado_em) >= date(?)', False), (data_ate, 'date(r.criado_em) <= date(?)', False)]:
        if value.strip():
            clauses.append(clause)
            params.append(f'%{value.strip()}%' if fuzzy else value.strip())
    pagina = max(1, min(pagina, 1000000))
    conn = get_connection()
    try:
        recipes = conn.execute('''SELECT r.id, r.titulo, r.imagem, r.criado_em, r.dificuldade, r.tempo_preparo, c.nome categoria, u.id autor_id, u.nome autor_nome, u.email autor_email, u.foto_perfil IS NOT NULL AS autor_tem_foto FROM receitas r LEFT JOIN categorias c ON c.id=r.categoria_id LEFT JOIN users u ON u.id=r.usuario_id WHERE ''' + ' AND '.join(clauses) + ' ORDER BY r.criado_em ASC, r.id ASC LIMIT 11 OFFSET ?', (*params, (pagina-1)*10)).fetchall()
    finally:
        conn.close()
    filters = dict(request.query_params)
    def page_url(number):
        return '/admin/aprovacoes?' + urlencode({**filters, 'pagina': number}) + '#resultados'
    return templates.TemplateResponse(request=request, name='admin_approvals.html', context={'admin': admin, 'recipes': recipes[:10], 'categories': get_categories(), 'difficulties': get_difficulties(include_unpublished=True), 'filters': filters, 'pagina': pagina, 'has_next': len(recipes) > 10, 'previous_url': page_url(pagina-1), 'next_url': page_url(pagina+1), 'csrf': csrf_token(request)})


@router.post('/receitas/{recipe_id}/moderacao', name='admin_recipe_moderate')
def moderate_recipe(request: Request, recipe_id: int, csrf: str = Form(...), decisao: str = Form(...)):
    require_admin(request, csrf)
    if decisao not in ('aprovada', 'reprovada'):
        raise HTTPException(status_code=422, detail='Decisão inválida.')
    conn = get_connection()
    try:
        result = conn.execute('UPDATE receitas SET status = ? WHERE id = ?', (decisao, recipe_id))
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail='Receita não encontrada.')
        conn.commit()
    finally:
        conn.close()
    return RedirectResponse(f'/admin/receitas/{recipe_id}?decisao={decisao}', status_code=303)
