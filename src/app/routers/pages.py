import sqlite3
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.repositories.recipe_repository import (
    category_exists,
    create_recipe,
    save_review,
    get_review_image,
    delete_review,
    get_categories,
    get_difficulties,
    get_latest_recipes,
    get_recipe_by_id,
    get_recipes_by_filters,
    get_review_by_user,
    get_top_rated_recipes,
    get_top_rated_cartoon_recipes,
    save_uploaded_recipe_images,
)

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_UPLOAD_IMAGES = 6
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def _creation_form(request: Request, error: str | None = None, form_data: dict | None = None):
    return templates.TemplateResponse(
        request=request,
        name="criar_receita.html",
        context={
            "user": request.session.get("user"),
            "categories": get_categories(),
            "error": error,
            "form_data": form_data or {},
        },
    )


def _validate_uploaded_files(files: list[UploadFile]) -> list[tuple[str, bytes]]:
    if len(files) > MAX_UPLOAD_IMAGES:
        raise ValueError(f"Você pode enviar até {MAX_UPLOAD_IMAGES} imagens.")

    validated: list[tuple[str, bytes]] = []
    for file in files or []:
        if file is None or file.filename in (None, ""):
            continue

        content = file.file.read()
        if len(content) == 0:
            raise ValueError("Uma das imagens selecionadas está vazia.")
        if len(content) > MAX_UPLOAD_BYTES:
            raise ValueError("Cada imagem deve ter até 5 MB.")

        mime = (file.content_type or "").lower()
        suffix = Path(file.filename).suffix.lower()
        if mime not in ALLOWED_IMAGE_TYPES and suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise ValueError("Formato inválido. Use JPG, PNG ou WEBP.")

        validated.append((file.filename, content))

    return validated


@router.get("/", name="index")
def index_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "user": request.session.get("user"),
            "top_rated_recipes": get_top_rated_recipes()[:4],
            "cartoon_recipes": get_top_rated_cartoon_recipes()[:3],
        },
    )


@router.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "error": request.query_params.get("error"),
            "next_url": request.query_params.get("next", ""),
        },
    )


@router.get("/receitas", name="receitas")
def recipes_page(
    request: Request,
    titulo: str = "",
    categoria_id: str | None = None,
    dificuldade: str = "",
):
    """Lista receitas reais do banco e aplica os filtros recebidos por query string."""
    selected_category_id = int(categoria_id) if categoria_id and categoria_id.isdigit() else None
    has_filters = bool(titulo.strip() or selected_category_id is not None or dificuldade.strip())

    return templates.TemplateResponse(
        request=request,
        name="receitas.html",
        context={
            "user": request.session.get("user"),
            "categories": get_categories(),
            "difficulties": get_difficulties(),
            "filters": {
                "titulo": titulo,
                "categoria_id": selected_category_id,
                "dificuldade": dificuldade,
            },
            "filtered_recipes": get_recipes_by_filters(titulo, selected_category_id, dificuldade)
            if has_filters
            else [],
            "has_filters": has_filters,
            "latest_recipes": get_latest_recipes(),
            "cartoon_recipes": get_top_rated_cartoon_recipes(),
            "top_rated_recipes": get_top_rated_recipes(),
        },
    )


@router.get("/receitas/nova", name="nova_receita")
def new_recipe_page(request: Request):
    if request.session.get("user") is None:
        return RedirectResponse("/login?next=/receitas/nova", status_code=303)
    return _creation_form(request)


@router.post("/receitas", name="criar_receita")
def create_recipe_page(
    request: Request,
    titulo: str = Form(...),
    descricao: str = Form(""),
    imagem: str = Form(""),
    tempo_preparo: str = Form(""),
    dificuldade: str = Form(""),
    categoria_id: str = Form(""),
    ingrediente_nome: list[str] = Form([]),
    ingrediente_quantidade: list[str] = Form([]),
    passo_descricao: list[str] = Form([]),
    imagens: list[UploadFile] = File([]),
):
    if request.session.get("user") is None:
        return RedirectResponse("/login?next=/receitas/nova", status_code=303)

    form_data = {
        "titulo": titulo,
        "descricao": descricao,
        "imagem": imagem,
        "tempo_preparo": tempo_preparo,
        "dificuldade": dificuldade,
        "categoria_id": categoria_id,
        "ingredientes": list(zip(ingrediente_nome, ingrediente_quantidade)),
        "passos": passo_descricao,
    }
    title = titulo.strip()
    description = descricao.strip()
    image = imagem.strip()
    preparation_time = tempo_preparo.strip()
    difficulty = dificuldade.strip()
    ingredients = [(name.strip(), quantity.strip()) for name, quantity in zip(ingrediente_nome, ingrediente_quantidade) if name.strip()]
    steps = [step.strip() for step in passo_descricao if step.strip()]

    if not title or len(title) > 150:
        return _creation_form(request, "Informe um título de até 150 caracteres.", form_data)
    if len(preparation_time) > 50 or len(difficulty) > 50:
        return _creation_form(request, "Um dos campos informados ultrapassa o tamanho permitido.", form_data)
    if image and len(image) > 255:
        return _creation_form(request, "A URL da imagem excede o limite permitido.", form_data)
    if not ingredients or any(len(name) > 100 or len(quantity) > 50 for name, quantity in ingredients):
        return _creation_form(request, "Adicione ao menos um ingrediente válido.", form_data)
    if not steps:
        return _creation_form(request, "Adicione ao menos uma etapa de preparo.", form_data)
    if categoria_id and not categoria_id.isdigit():
        return _creation_form(request, "A categoria informada é inválida.", form_data)
    selected_category_id = int(categoria_id) if categoria_id else None
    if selected_category_id is not None and not category_exists(selected_category_id):
        return _creation_form(request, "A categoria selecionada não existe.", form_data)

    try:
        uploaded_files = _validate_uploaded_files(imagens)
    except ValueError as exc:
        return _creation_form(request, str(exc), form_data)

    try:
        recipe_id = create_recipe(
            title,
            description,
            image,
            preparation_time,
            difficulty,
            selected_category_id,
            ingredients,
            steps,
            image_paths=None,
            user_id=request.session["user"]["id"],
        )
        if uploaded_files:
            save_uploaded_recipe_images(recipe_id, uploaded_files)
    except sqlite3.DatabaseError:
        return _creation_form(request, "Não foi possível salvar a receita. Tente novamente.", form_data)
    return RedirectResponse("/receitas?enviada=1", status_code=303)


@router.get("/receita/{recipe_id}", name="receita")
def recipe_page(request: Request, recipe_id: int):
    recipe_data = get_recipe_by_id(recipe_id, published_only=True)
    user = request.session.get("user")
    if recipe_data is None:
        return templates.TemplateResponse(
            request=request,
            name="receita.html",
            context={"user": user, "recipe_data": None},
            status_code=404,
        )
    is_favorite = False
    account_csrf = None
    if user:
        from app.database import get_connection
        from app.routers.account import csrf_token
        conn = get_connection()
        try:
            is_favorite = bool(conn.execute('SELECT 1 FROM favoritos WHERE usuario_id=? AND receita_id=?', (user['id'], recipe_id)).fetchone())
        finally:
            conn.close()
        account_csrf = csrf_token(request)
    return templates.TemplateResponse(
        request=request,
        name="receita.html",
        context={
            "user": user,
            "recipe_data": recipe_data,
            "user_review": get_review_by_user(recipe_id, user["id"]) if user else None,
            "created": request.query_params.get("created") == "1",
            "is_favorite": is_favorite,
            "account_csrf": account_csrf,
        },
    )


@router.post("/receita/{recipe_id}/avaliacoes", name="avaliar_receita")
def review_recipe(
    request: Request,
    recipe_id: int,
    nota: int = Form(...),
    comentario: str = Form(""),
    imagens: list[UploadFile] = File([]),
):
    return _save_review(request, recipe_id, nota, comentario, imagens, [], False)


@router.post("/receita/{recipe_id}/avaliacoes/editar", name="editar_avaliacao")
def edit_review(request: Request, recipe_id: int, nota: int = Form(...), comentario: str = Form(""), imagens: list[UploadFile] = File([]), remover_imagens: list[int] = Form([])):
    return _save_review(request, recipe_id, nota, comentario, imagens, remover_imagens, True)


def _save_review(request, recipe_id, nota, comentario, imagens, remover_imagens, edit):
    user = request.session.get("user")
    if user is None:
        return RedirectResponse(f"/login?next=/receita/{recipe_id}", status_code=303)
    if get_recipe_by_id(recipe_id, published_only=True) is None:
        raise HTTPException(status_code=404, detail="Receita não encontrada")
    if not 1 <= nota <= 5:
        raise HTTPException(status_code=422, detail="A nota deve estar entre 1 e 5")
    if len(comentario) > 1000:
        raise HTTPException(status_code=422, detail="O comentário deve ter até 1000 caracteres.")
    uploads = [file for file in imagens if file and file.filename]
    if len(uploads) > 3:
        raise HTTPException(status_code=422, detail="Cada avaliação pode ter até 3 imagens.")
    images = []
    for file in uploads:
        content = file.file.read(MAX_UPLOAD_BYTES + 1)
        if not content or len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=422, detail="Cada imagem deve ter até 5 MB e não pode estar vazia.")
        if content.startswith(b'\xff\xd8\xff'):
            mime = 'image/jpeg'
        elif content.startswith(b'\x89PNG\r\n\x1a\n'):
            mime = 'image/png'
        elif content.startswith(b'RIFF') and content[8:12] == b'WEBP':
            mime = 'image/webp'
        else:
            raise HTTPException(status_code=422, detail="Formato inválido. Use JPG, PNG ou WEBP.")
        images.append((mime, content))
    try:
        save_review(recipe_id, user["id"], nota, comentario.strip(), images, remover_imagens, edit)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return RedirectResponse(f"/receita/{recipe_id}#avaliacoes", status_code=303)


@router.get("/avaliacoes/imagens/{image_id}", name="imagem_avaliacao")
def review_image(image_id: int):
    image = get_review_image(image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Imagem não encontrada")
    return Response(content=image["conteudo"], media_type=image["content_type"], headers={"X-Content-Type-Options": "nosniff"})


@router.post("/receita/{recipe_id}/avaliacoes/excluir")
def delete_recipe_review(request: Request, recipe_id: int):
    user = request.session.get("user")
    if user is None:
        return RedirectResponse(f"/login?next=/receita/{recipe_id}", status_code=303)
    if get_recipe_by_id(recipe_id, published_only=True) is None:
        raise HTTPException(status_code=404, detail="Receita não encontrada")

    review = get_review_by_user(recipe_id, user["id"])
    if review is None:
        raise HTTPException(status_code=403, detail="Você não pode excluir essa avaliação.")

    delete_review(recipe_id, user["id"])
    return RedirectResponse(f"/receita/{recipe_id}#avaliacoes", status_code=303)
