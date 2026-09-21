from pathlib import Path

from app.database import get_connection


UPLOAD_ROOT = Path(__file__).resolve().parent.parent / "static" / "uploads" / "recipes"

RECIPE_FIELDS = """
    receitas.id,
    receitas.titulo,
    receitas.descricao,
    receitas.imagem,
    receitas.tempo_preparo,
    receitas.dificuldade,
    receitas.criado_em,
    categorias.nome AS categoria_nome
"""


def _fetch_all(query: str, params: tuple = ()):
    conn = get_connection()
    try:
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def get_categories():
    return _fetch_all("SELECT id, nome FROM categorias ORDER BY nome COLLATE NOCASE")


def category_exists(category_id: int) -> bool:
    return _fetch_all("SELECT 1 FROM categorias WHERE id = ?", (category_id,)) != []


def get_difficulties():
    return _fetch_all(
        """
        SELECT DISTINCT dificuldade
        FROM receitas
        WHERE dificuldade IS NOT NULL AND TRIM(dificuldade) <> ''
        ORDER BY dificuldade COLLATE NOCASE
        """
    )


def get_recipes_by_filters(titulo: str, categoria_id: int | None, dificuldade: str):
    clauses = []
    params = []

    if titulo.strip():
        clauses.append("receitas.titulo LIKE ?")
        params.append(f"%{titulo.strip()}%")
    if categoria_id is not None:
        clauses.append("receitas.categoria_id = ?")
        params.append(categoria_id)
    if dificuldade.strip():
        clauses.append("LOWER(receitas.dificuldade) = LOWER(?)")
        params.append(dificuldade.strip())

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _fetch_all(
        f"""
        SELECT {RECIPE_FIELDS}
        FROM receitas
        LEFT JOIN categorias ON receitas.categoria_id = categorias.id
        {where}
        ORDER BY receitas.criado_em DESC
        """,
        tuple(params),
    )


def get_latest_recipes():
    return _fetch_all(
        f"""
        SELECT {RECIPE_FIELDS}
        FROM receitas
        LEFT JOIN categorias ON receitas.categoria_id = categorias.id
        ORDER BY receitas.criado_em DESC
        """
    )


def get_top_rated_recipes():
    return _fetch_all(
        f"""
        SELECT {RECIPE_FIELDS}, AVG(avaliacoes.nota) AS media_avaliacoes,
               COUNT(avaliacoes.id) AS total_avaliacoes
        FROM receitas
        LEFT JOIN categorias ON receitas.categoria_id = categorias.id
        INNER JOIN avaliacoes ON avaliacoes.receita_id = receitas.id
        GROUP BY receitas.id, receitas.titulo, receitas.descricao, receitas.imagem,
                 receitas.tempo_preparo, receitas.dificuldade, receitas.criado_em,
                 categorias.nome
        ORDER BY media_avaliacoes DESC, total_avaliacoes DESC, receitas.criado_em DESC
        """
    )


def get_recipe_by_id(recipe_id: int):
    """Busca os dados que compõem a página de uma receita.

    As consultas separadas para ingredientes, preparo, galeria e avaliações evitam que
    os relacionamentos 1:N multipliquem linhas da receita principal.
    """
    conn = get_connection()
    try:
        recipe = conn.execute(
            f"""
            SELECT {RECIPE_FIELDS},
                   AVG(avaliacoes.nota) AS media_avaliacoes,
                   COUNT(avaliacoes.id) AS total_avaliacoes
            FROM receitas
            LEFT JOIN categorias ON receitas.categoria_id = categorias.id
            LEFT JOIN avaliacoes ON avaliacoes.receita_id = receitas.id
            WHERE receitas.id = ?
            GROUP BY receitas.id, receitas.titulo, receitas.descricao, receitas.imagem,
                     receitas.tempo_preparo, receitas.dificuldade, receitas.criado_em,
                     categorias.nome
            """,
            (recipe_id,),
        ).fetchone()

        if recipe is None:
            return None

        ingredients = conn.execute(
            """
            SELECT id, nome, quantidade
            FROM ingredientes
            WHERE receita_id = ?
            ORDER BY id
            """,
            (recipe_id,),
        ).fetchall()
        steps = conn.execute(
            """
            SELECT id, passo_numero, descricao
            FROM preparo
            WHERE receita_id = ?
            ORDER BY CASE WHEN passo_numero IS NULL THEN 1 ELSE 0 END,
                     passo_numero, id
            """,
            (recipe_id,),
        ).fetchall()
        gallery = conn.execute(
            """
            SELECT id, caminho, ordem
            FROM receita_imagens
            WHERE receita_id = ?
            ORDER BY ordem, id
            """,
            (recipe_id,),
        ).fetchall()
        if not gallery and recipe["imagem"]:
            gallery = [
                {"id": None, "caminho": recipe["imagem"], "ordem": 1}
            ]
        reviews = conn.execute(
            """
            SELECT avaliacoes.id, avaliacoes.nota, avaliacoes.comentario,
                   avaliacoes.criado_em, users.nome AS usuario_nome, avaliacoes.usuario_id
            FROM avaliacoes
            LEFT JOIN users ON users.id = avaliacoes.usuario_id
            WHERE avaliacoes.receita_id = ?
            ORDER BY avaliacoes.criado_em DESC, avaliacoes.id DESC
            """,
            (recipe_id,),
        ).fetchall()
        return {
            "recipe": recipe,
            "ingredients": ingredients,
            "steps": steps,
            "gallery": gallery,
            "reviews": reviews,
        }
    finally:
        conn.close()


def get_review_by_user(recipe_id: int, user_id: int):
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT id, usuario_id, receita_id, nota, comentario, criado_em
            FROM avaliacoes
            WHERE receita_id = ? AND usuario_id = ?
            LIMIT 1
            """,
            (recipe_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def create_review(recipe_id: int, user_id: int, rating: int, comment: str | None):
    conn = get_connection()
    try:
        existing = get_review_by_user(recipe_id, user_id)
        if existing is not None:
            raise ValueError("A avaliação já existe para este usuário e receita.")
        conn.execute(
            """
            INSERT INTO avaliacoes (usuario_id, receita_id, nota, comentario)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, recipe_id, rating, comment or None),
        )
        conn.commit()
    finally:
        conn.close()


def delete_review(recipe_id: int, user_id: int) -> bool:
    conn = get_connection()
    try:
        result = conn.execute(
            "DELETE FROM avaliacoes WHERE receita_id = ? AND usuario_id = ?",
            (recipe_id, user_id),
        )
        conn.commit()
        return result.rowcount > 0
    finally:
        conn.close()


def create_recipe(
    title: str,
    description: str,
    image: str | None,
    preparation_time: str | None,
    difficulty: str | None,
    category_id: int | None,
    ingredients: list[tuple[str, str | None]],
    steps: list[str],
    image_paths: list[str] | None = None,
) -> int:
    """Cria todos os dados da receita em uma única transação."""
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        primary_image = (image_paths or [image])[0] if (image_paths or image) else None
        cursor = conn.execute(
            """
            INSERT INTO receitas (titulo, descricao, imagem, tempo_preparo, dificuldade, categoria_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (title, description or None, primary_image, preparation_time or None, difficulty or None, category_id),
        )
        recipe_id = cursor.lastrowid
        conn.executemany(
            "INSERT INTO ingredientes (receita_id, nome, quantidade) VALUES (?, ?, ?)",
            [(recipe_id, name, quantity or None) for name, quantity in ingredients],
        )
        conn.executemany(
            "INSERT INTO preparo (receita_id, passo_numero, descricao) VALUES (?, ?, ?)",
            [(recipe_id, index, description) for index, description in enumerate(steps, start=1)],
        )
        if image_paths:
            conn.executemany(
                "INSERT INTO receita_imagens (receita_id, caminho, ordem) VALUES (?, ?, ?)",
                [(recipe_id, path, index) for index, path in enumerate(image_paths, start=1)],
            )
        conn.commit()
        return recipe_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def save_uploaded_recipe_images(recipe_id: int, uploaded_images: list[tuple[str, bytes]]) -> list[str]:
    if not uploaded_images:
        return []

    recipe_dir = UPLOAD_ROOT / str(recipe_id)
    recipe_dir.mkdir(parents=True, exist_ok=True)
    saved_paths = []
    for index, (filename, content) in enumerate(uploaded_images, start=1):
        suffix = Path(filename).suffix or ".jpg"
        safe_name = f"{recipe_id}_{index}{suffix.lower()}"
        dest = recipe_dir / safe_name
        dest.write_bytes(content)
        saved_paths.append(f"/static/uploads/recipes/{recipe_id}/{safe_name}")

    conn = get_connection()
    try:
        conn.execute("DELETE FROM receita_imagens WHERE receita_id = ?", (recipe_id,))
        conn.executemany(
            "INSERT INTO receita_imagens (receita_id, caminho, ordem) VALUES (?, ?, ?)",
            [(recipe_id, path, index) for index, path in enumerate(saved_paths, start=1)],
        )
        conn.execute("UPDATE receitas SET imagem = ? WHERE id = ?", (saved_paths[0], recipe_id))
        conn.commit()
    finally:
        conn.close()
    return saved_paths
