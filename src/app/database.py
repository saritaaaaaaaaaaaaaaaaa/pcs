import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE = BASE_DIR / "data" / "app.db"


def get_connection():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _uses_sqlite_integer_primary_key(conn, table_name: str) -> bool:
    columns = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return bool(columns) and columns[0]["name"] == "id" and columns[0]["type"].upper() == "INTEGER"


def _create_recipe_tables(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS receitas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            descricao TEXT,
            imagem TEXT,
            tempo_preparo TEXT,
            dificuldade TEXT,
            categoria_id INTEGER,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (categoria_id) REFERENCES categorias(id) ON DELETE SET NULL
        );
        CREATE TABLE IF NOT EXISTS ingredientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            receita_id INTEGER NOT NULL,
            nome TEXT NOT NULL,
            quantidade TEXT,
            FOREIGN KEY (receita_id) REFERENCES receitas(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS preparo (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            receita_id INTEGER NOT NULL,
            passo_numero INTEGER,
            descricao TEXT,
            FOREIGN KEY (receita_id) REFERENCES receitas(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS receita_imagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            receita_id INTEGER NOT NULL,
            caminho TEXT NOT NULL,
            ordem INTEGER NOT NULL DEFAULT 1,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (receita_id) REFERENCES receitas(id) ON DELETE CASCADE
        );
    """)


def ensure_default_categories(conn):
    default_categories = [
        "Massas",
        "Carnes",
        "Frango",
        "Peixes e frutos do mar",
        "Saladas",
        "Sopas e caldos",
        "Arroz e acompanhamentos",
        "Lanches",
        "Pães",
        "Bolos",
        "Doces e sobremesas",
        "Tortas",
        "Bebidas",
        "Café da manhã",
        "Molhos",
        "Receitas saudáveis",
        "Receitas vegetarianas",
    ]

    existing = conn.execute("SELECT id, nome FROM categorias").fetchall()
    seen = set()
    for row in existing:
        name = (row["nome"] or "").strip()
        if name:
            seen.add(name.casefold())

    for name in default_categories:
        normalized = name.strip()
        if normalized.casefold() not in seen:
            conn.execute("INSERT INTO categorias (nome) VALUES (?)", (normalized,))
            seen.add(normalized.casefold())

    duplicates = conn.execute(
        "SELECT MIN(id) AS keep_id, LOWER(TRIM(nome)) AS normalized_name FROM categorias GROUP BY LOWER(TRIM(nome)) HAVING COUNT(*) > 1"
    ).fetchall()
    for row in duplicates:
        conn.execute(
            "DELETE FROM categorias WHERE LOWER(TRIM(nome)) = ? AND id != ?",
            (row["normalized_name"], row["keep_id"]),
        )


def _recreate_table_with_correct_references(conn, table_name: str, create_sql: str):
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        rows = conn.execute(f"SELECT * FROM {table_name}").fetchall()
        conn.execute(f"ALTER TABLE {table_name} RENAME TO {table_name}_legacy")
        conn.execute(f"DROP TABLE IF EXISTS {table_name}")
        conn.execute(create_sql)
        if rows:
            columns = [
                column["name"]
                for column in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
            ]
            seen = set()
            for row in rows:
                key = None
                if table_name in {"avaliacoes", "favoritos"}:
                    key = (row["usuario_id"], row["receita_id"])
                if key is not None and key in seen:
                    continue
                if key is not None:
                    seen.add(key)
                values = tuple(row[col] for col in columns)
                placeholders = ", ".join("?" for _ in columns)
                conn.execute(
                    f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({placeholders})",
                    values,
                )
        conn.execute(f"DROP TABLE {table_name}_legacy")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def migrate_review_schema(conn):
    table_exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'avaliacoes'"
    ).fetchone()
    if not table_exists:
        conn.execute(
            """
            CREATE TABLE avaliacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                receita_id INTEGER NOT NULL,
                nota INTEGER CHECK (nota >= 1 AND nota <= 5),
                comentario TEXT,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (usuario_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (receita_id) REFERENCES receitas(id) ON DELETE CASCADE,
                UNIQUE (usuario_id, receita_id)
            )
            """
        )
    else:
        table_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'avaliacoes'"
        ).fetchone()
        if table_sql is not None and ("usuarios" in (table_sql["sql"] or "").lower() or "receitas_legacy" in (table_sql["sql"] or "").lower()):
            _recreate_table_with_correct_references(
                conn,
                "avaliacoes",
                """
                CREATE TABLE avaliacoes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    usuario_id INTEGER NOT NULL,
                    receita_id INTEGER NOT NULL,
                    nota INTEGER CHECK (nota >= 1 AND nota <= 5),
                    comentario TEXT,
                    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (usuario_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (receita_id) REFERENCES receitas(id) ON DELETE CASCADE,
                    UNIQUE (usuario_id, receita_id)
                )
                """,
            )

    duplicates = conn.execute(
        """
        SELECT usuario_id, receita_id, MIN(id) AS keep_id
        FROM avaliacoes
        GROUP BY usuario_id, receita_id
        HAVING COUNT(*) > 1
        """
    ).fetchall()
    for duplicate in duplicates:
        conn.execute(
            "DELETE FROM avaliacoes WHERE usuario_id = ? AND receita_id = ? AND id != ?",
            (duplicate["usuario_id"], duplicate["receita_id"], duplicate["keep_id"]),
        )

    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_avaliacoes_usuario_receita ON avaliacoes (usuario_id, receita_id)"
    )

    favoritos_exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'favoritos'"
    ).fetchone()
    if favoritos_exists:
        favorite_sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'favoritos'"
        ).fetchone()
        if favorite_sql is not None and ("usuarios" in (favorite_sql["sql"] or "").lower() or "receitas_legacy" in (favorite_sql["sql"] or "").lower()):
            _recreate_table_with_correct_references(
                conn,
                "favoritos",
                """
                CREATE TABLE favoritos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    usuario_id INTEGER NOT NULL,
                    receita_id INTEGER NOT NULL,
                    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (usuario_id, receita_id),
                    FOREIGN KEY (usuario_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (receita_id) REFERENCES receitas(id) ON DELETE CASCADE
                )
                """,
            )


def migrate_recipe_schema(conn):
    """Converte o esquema legado de receitas para chaves válidas no SQLite.

    As tabelas originais usavam ``INT AUTO_INCREMENT``, sintaxe de MySQL que
    permite IDs nulos no SQLite. A migração é executada somente uma vez e
    copia categorias, receitas, ingredientes e passos antes de remover as
    tabelas legadas.
    """
    required_tables = ("categorias", "receitas", "ingredientes", "preparo", "receita_imagens")
    existing_tables = {
        row["name"]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    if not all(table in existing_tables for table in required_tables):
        _create_recipe_tables(conn)
        return
    if all(_uses_sqlite_integer_primary_key(conn, table) for table in required_tables):
        return

    legacy_rows = {}
    for table in required_tables:
        legacy_rows[table] = conn.execute(f"SELECT rowid AS legacy_rowid, * FROM {table}").fetchall()
        conn.execute(f"ALTER TABLE {table} RENAME TO {table}_legacy")

    _create_recipe_tables(conn)

    category_ids = {}
    for category in legacy_rows["categorias"]:
        cursor = conn.execute("INSERT INTO categorias (nome) VALUES (?)", (category["nome"],))
        category_ids[category["legacy_rowid"]] = cursor.lastrowid
        if category["id"] is not None:
            category_ids[category["id"]] = cursor.lastrowid

    recipe_ids = {}
    for recipe in legacy_rows["receitas"]:
        category_id = category_ids.get(recipe["categoria_id"])
        cursor = conn.execute(
            """
            INSERT INTO receitas (titulo, descricao, imagem, tempo_preparo, dificuldade, categoria_id, criado_em)
            VALUES (?, ?, ?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP))
            """,
            (
                recipe["titulo"], recipe["descricao"], recipe["imagem"], recipe["tempo_preparo"],
                recipe["dificuldade"], category_id, recipe["criado_em"],
            ),
        )
        recipe_ids[recipe["legacy_rowid"]] = cursor.lastrowid
        if recipe["id"] is not None:
            recipe_ids[recipe["id"]] = cursor.lastrowid

    for ingredient in legacy_rows["ingredientes"]:
        recipe_id = recipe_ids.get(ingredient["receita_id"])
        if recipe_id is not None:
            conn.execute(
                "INSERT INTO ingredientes (receita_id, nome, quantidade) VALUES (?, ?, ?)",
                (recipe_id, ingredient["nome"], ingredient["quantidade"]),
            )
    for step in legacy_rows["preparo"]:
        recipe_id = recipe_ids.get(step["receita_id"])
        if recipe_id is not None:
            conn.execute(
                "INSERT INTO preparo (receita_id, passo_numero, descricao) VALUES (?, ?, ?)",
                (recipe_id, step["passo_numero"], step["descricao"]),
            )

    for table in reversed(required_tables):
        conn.execute(f"DROP TABLE {table}_legacy")


def create_tables():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha_hash TEXT NOT NULL,
            data_nascimento TEXT NOT NULL,
            telefone TEXT,
            nivel TEXT NOT NULL,
            ativo INTEGER DEFAULT 1
        )
    """)
    migrate_recipe_schema(conn)
    ensure_default_categories(conn)
    migrate_review_schema(conn)
    conn.commit()
    conn.close()
