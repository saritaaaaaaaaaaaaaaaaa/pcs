# AGENTS.md

## Escopo e estado deste documento

Este arquivo descreve o estado observado do projeto em 2026-09-20. Ele deve ser lido antes de alterar o projeto. As informacoes abaixo foram derivadas dos arquivos do repositorio, da aplicacao carregada e de uma inspeção direta de `src/data/app.db`.

Nao foram feitas alteracoes em codigo, templates, estilos ou banco durante esta documentacao. O unico arquivo novo desta tarefa e este `AGENTS.md`.

O working tree ja continha alteracoes do usuario em:

- `src/app/templates/index.html`;
- `src/app/templates/receitas.html`;
- `src/app/templates/login.html`;
- `src/app/templates/partials/recipe_cards.html`;
- `src/app/templates/receita.html`;
- `src/app/static/css/receita.css`;
- `src/app/routers/auth.py`;
- `src/app/routers/pages.py`;
- `src/app/repositories/recipe_repository.py`;
- `src/data/app.db`;
- arquivos `__pycache__` gerados localmente;
- `banco_de_dados.txt`.

Nao reverter essas alteracoes automaticamente.

## Objetivo do projeto

O projeto e uma aplicacao web de receitas tematicas de desenhos animados. A identidade visual usa os nomes `FoodToon`, `Receitas Animadas` e `PC'S` em partes diferentes da interface.

O comportamento implementado atualmente e:

- pagina inicial visual/promocional;
- cadastro de usuario por formulario HTML;
- login por e-mail e senha;
- logout e sessao baseada em cookie assinado;
- listagem de receitas com filtros por titulo, categoria e dificuldade;
- listagem das receitas mais recentes;
- ranking de receitas avaliadas;
- pagina dinamica de detalhe de receita e envio de avaliacao;
- prototipo estatico de comentarios/upload em `src/tests/paginareceitas.html`.

O backend ainda nao implementa cadastro/edicao/exclusao de receitas, comentarios persistentes ou favoritos. Detalhes de receita e avaliacoes com comentario ja possuem fluxo implementado.

## Arquitetura

A aplicacao usa uma estrutura simples em camadas:

```text
main.py                         entrada pela raiz
src/app/main.py                 instancia/configura o FastAPI
src/app/routers/                rotas de paginas e autenticacao
src/app/services/               regras de servico
src/app/repositories/           acesso direto ao SQLite
src/app/models/                 dataclasses usadas pelo fluxo web
src/app/schemas/                modelos Pydantic, parcialmente nao utilizados
src/app/utils/                  hash e verificacao de senha
src/app/templates/              paginas Jinja2
src/app/static/                 CSS e imagens
src/data/app.db                 banco SQLite
```

Nao existe um frontend separado com build propria. O frontend e servido pelo FastAPI usando Jinja2 e arquivos estaticos.

## Estrutura de arquivos

### Raiz

- `main.py`: entrada para execucao pela raiz. Adiciona `src` a `sys.path` e exporta `app` de `app.main`.
- `README.md`: README em UTF-16 LE com CRLF. O conteudo observado e essencialmente `# pcs` e `fastapi dev main.py`. Nao ha documentacao operacional completa.
- `AGENTS.md`: este documento.
- `banco_de_dados.txt`: descricao anterior do banco, util como referencia, mas a fonte de verdade do esquema atual e `src/data/app.db` junto com o codigo.
- `.venv/`: ambiente virtual local, nao e codigo da aplicacao. Foi observado com Python 3.14 e dependencias instaladas.

### `src/`

- `src/requirements.txt`: dependencias Python declaradas.
- `src/.env`: existe, mas esta vazio. Nenhuma variavel e carregada pelo codigo.
- `src/README.md`: vazio.
- `src/check_db.py`: abre `data/app.db` usando caminho relativo e imprime nomes de tabelas. Deve ser executado a partir de `src`; executado da raiz, o caminho relativo nao aponta para o banco esperado.
- `src/data/app.db`: banco SQLite persistido usado pela aplicacao.
- `src/tests/paginareceitas.html`: prototipo HTML independente de uma pagina de detalhe de receita. Nao e registrado como rota FastAPI.

### `src/app/`

- `src/app/main.py`: cria o objeto FastAPI, configura o lifespan, a chave da sessao, arquivos estaticos e inclui `pages.router` e `auth.router`.
- `src/app/database.py`: calcula o caminho do banco, abre conexoes SQLite com `sqlite3.Row` e cria somente a tabela `users` em `create_tables()`.
- `src/app/config.py`: vazio; nao ha configuracao centralizada.
- `src/app/dependencies.py`: vazio; nao ha dependencias FastAPI reutilizaveis.
- `src/app/models/__init__.py`: vazio.
- `src/app/routers/__init__.py`: vazio.
- `src/app/schemas/__init__.py`: vazio.
- `src/app/services/__init__.py`: vazio.

### Modelos e schemas

- `src/app/models/user.py`: dataclass `User` com `id`, `nome`, `email`, `data_nascimento`, `telefone`, `nivel`, `ativo` e `senha_hash`.
- `src/app/schemas/user.py`: schemas Pydantic `UserCreate`, `UserLogin` e `UserResponse`. `UserCreate` usa o campo `senha`; `UserResponse` representa dados sem senha.

### Repositorios e servicos

- `src/app/repositories/user_repository.py`: insere usuarios em `users` e busca usuario por e-mail.
- `src/app/repositories/recipe_repository.py`: consulta `categorias`, `receitas`, `ingredientes`, `preparo` e `avaliacoes`; fornece categorias, dificuldades, receitas filtradas, receitas recentes, ranking, dados completos de uma receita e insercao de avaliacao.
- `src/app/services/user_service.py`: transforma a senha em hash no cadastro e valida hash/ativo no login.
- `src/app/utils/security.py`: usa `passlib.context.CryptContext` com bcrypt.

### Routers

- `src/app/routers/pages.py`: paginas `/`, `/login` e `/receitas`.
- `src/app/routers/auth.py`: paginas/acoes de cadastro, login e logout.
- `src/app/routers/users.py`: define `POST /users/`, mas o router nao e incluido em `src/app/main.py`.

### Templates

- `src/app/templates/index.html`: landing page visual com hero, categorias estaticas, seis cards de receitas estaticos, CTA e rodape. A busca/categorias/cards da home nao estao ligados a consultas reais do banco.
- `src/app/templates/login.html`: formulario HTML de login; mostra mensagens para `invalid` e `registered`.
- `src/app/templates/cadastro.html`: formulario HTML de cadastro; mostra erro de e-mail duplicado.
- `src/app/templates/receitas.html`: pagina ligada ao backend para filtros e secoes de receitas recentes/avaliadas.
- `src/app/templates/partials/recipe_cards.html`: partial reutilizavel para cards de receitas; usa campos vindos do repositorio.
- `src/app/templates/receita.html`: pagina dinamica de detalhe da receita, com ingredientes, preparo, resumo de avaliacoes, formulario de review e lista de reviews persistidos.

### Estilos e assets

- `src/app/static/css/style.css`: estilo curto e generico; nao e referenciado pelos templates principais observados.
- `src/app/static/css/login.css`: layout e animacoes da tela de login.
- `src/app/static/css/cadastro.css`: layout e animacoes da tela de cadastro.
- `src/app/static/css/receitas.css`: layout responsivo da pagina de receitas.
- `src/app/static/css/receita.css`: estilos adicionais para a pagina de detalhe da receita.
- `src/app/static/img/logo5.png`: PNG RGBA de 666 x 375, usado como logo.
- Os templates carregam `Pacifico` e `Nunito` do Google Fonts. Isso e uma integracao externa do frontend e depende de acesso a rede no navegador.

## Tecnologias e dependencias

- Python.
- FastAPI.
- Uvicorn.
- Jinja2/Jinja2Templates.
- Starlette `SessionMiddleware`.
- SQLite via biblioteca padrao `sqlite3`.
- Pydantic para schemas do endpoint nao registrado.
- `python-multipart` para formularios `Form`.
- `passlib[bcrypt]` e `bcrypt<5` para senhas.
- `itsdangerous` para a sessao do Starlette.
- HTML, CSS e JavaScript inline no prototipo estatico.

Dependencias declaradas em `src/requirements.txt`:

```text
fastapi
uvicorn[standard]
jinja2
python-multipart
passlib[bcrypt]
bcrypt<5
itsdangerous
```

Nao ha `pyproject.toml`, `package.json`, Dockerfile, docker-compose, pipeline de CI ou configuracao de build frontend identificados.

## Como executar

### Instalacao

A partir da raiz:

```bash
cd ~/pcs
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r src/requirements.txt
```

O ambiente local observado ja possui `.venv`. O comando `fastapi` so fica disponivel quando o ambiente esta ativo, ou quando o caminho `.venv/bin/fastapi` e usado diretamente.

### Backend e frontend integrados

Nao ha processos separados de frontend e backend. O FastAPI serve as paginas Jinja2 e os arquivos estaticos.

Comando recomendado, a partir da raiz:

```bash
cd ~/pcs
source .venv/bin/activate
PYTHONPATH=src uvicorn app.main:app --reload
```

Alternativa sem ativar o ambiente:

```bash
cd ~/pcs
PYTHONPATH=src .venv/bin/uvicorn app.main:app --reload
```

A entrada da raiz tambem exporta `app`, portanto esta forma pode ser usada quando o ambiente estiver ativo:

```bash
cd ~/pcs
source .venv/bin/activate
uvicorn main:app --reload
```

Acesse `http://127.0.0.1:8000`.

O comando `fastapi dev main.py` documentado no README pode falhar dependendo do diretorio e do ambiente. Executa-lo dentro de `src/app` pode causar `fastapi: command not found` quando o venv nao esta ativo e/ou problemas de importacao do pacote `app`. O caminho explicito com `PYTHONPATH=src` e mais previsivel.

### Verificacao do banco

```bash
cd ~/pcs/src
../.venv/bin/python check_db.py
```

Para inspecao direta:

```bash
cd ~/pcs
sqlite3 src/data/app.db '.schema'
sqlite3 src/data/app.db 'PRAGMA integrity_check;'
```

Nao existem testes automatizados identificados.

## Configuracao e ambiente

- `src/.env` existe e esta vazio.
- O codigo nao carrega `.env` e nao usa `os.getenv` ou biblioteca de configuracao observada.
- O caminho do banco e fixo/calculado em `src/app/database.py`: `src/data/app.db`.
- A chave de sessao esta fixa em `src/app/main.py` como `troque-esta-chave-por-uma-segura`.
- Host, porta, modo reload e outras configuracoes sao definidos pelo comando de execucao, nao por arquivo do projeto.
- Nao ha configuracao de producao identificada.

## Banco de dados atual

### Local e estado

Banco: `src/data/app.db`.

Na inspecao atual:

- `PRAGMA integrity_check` retornou `ok`.
- `PRAGMA foreign_keys` retornou `0` na conexao SQLite usada para inspeccao; a aplicacao tambem nao executa `PRAGMA foreign_keys = ON`.
- `PRAGMA user_version` e `0`.
- 6 registros em `users`.
- 2 registros em `categorias`.
- 0 registros em `receitas`.
- 0 registros em `ingredientes`.
- 0 registros em `preparo`.
- 0 registros em `avaliacoes`.
- 0 registros em `favoritos`.
- `sqlite_sequence` contem sequencia de `users` com valor 8.

### Tabelas

#### `users`

Criada por `create_tables()`:

- `id INTEGER PRIMARY KEY AUTOINCREMENT`;
- `nome TEXT NOT NULL`;
- `email TEXT UNIQUE NOT NULL`;
- `senha_hash TEXT NOT NULL`;
- `data_nascimento TEXT NOT NULL`;
- `telefone TEXT`;
- `nivel TEXT NOT NULL`;
- `ativo INTEGER DEFAULT 1`.

O fluxo web de cadastro/login usa esta tabela. `ativo` e tratado como booleano pelo servico, embora armazenado como inteiro SQLite.

#### `categorias`

- `id INT AUTO_INCREMENT PRIMARY KEY`;
- `nome VARCHAR(50) NOT NULL`.

Consultada pelo filtro de categorias. A declaracao usa uma forma de tipo/auto incremento associada a MySQL, nao o formato recomendado para autoincremento SQLite.

#### `receitas`

- `id INT AUTO_INCREMENT PRIMARY KEY`;
- `titulo VARCHAR(150) NOT NULL`;
- `descricao TEXT`;
- `imagem VARCHAR(255)`;
- `tempo_preparo VARCHAR(50)`;
- `dificuldade VARCHAR(50)`;
- `categoria_id INT`;
- `criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP`.

Relacao observada: `receitas.categoria_id -> categorias.id` com `ON DELETE SET NULL`.

#### `ingredientes`

- `id INT AUTO_INCREMENT PRIMARY KEY`;
- `receita_id INT NOT NULL`;
- `nome VARCHAR(100) NOT NULL`;
- `quantidade VARCHAR(50)`.

Relacao observada: `ingredientes.receita_id -> receitas.id` com `ON DELETE CASCADE`.

#### `preparo`

- `id INT AUTO_INCREMENT PRIMARY KEY`;
- `receita_id INT NOT NULL`;
- `passo_numero INT`;
- `descricao TEXT`.

Relacao observada: `preparo.receita_id -> receitas.id` com `ON DELETE CASCADE`.

#### `avaliacoes`

- `id INT AUTO_INCREMENT PRIMARY KEY`;
- `usuario_id INT NOT NULL`;
- `receita_id INT NOT NULL`;
- `nota INT CHECK (nota >= 1 AND nota <= 5)`;
- `comentario TEXT`;
- `criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP`.

Relacoes observadas:

- `avaliacoes.receita_id -> receitas.id` com `ON DELETE CASCADE`;
- `avaliacoes.usuario_id -> usuarios.id` com `ON DELETE CASCADE`.

`usuarios` nao existe no banco observado; a tabela de usuarios real e `users`. Essa e uma inconsistência que deve ser considerada antes de implementar ou ativar avaliacao.

#### `favoritos`

- `id INT AUTO_INCREMENT PRIMARY KEY`;
- `usuario_id INT NOT NULL`;
- `receita_id INT NOT NULL`;
- `criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP`;
- `UNIQUE (usuario_id, receita_id)`.

Relacoes observadas:

- `favoritos.receita_id -> receitas.id` com `ON DELETE CASCADE`;
- `favoritos.usuario_id -> usuarios.id` com `ON DELETE CASCADE`.

Novamente, `usuarios` nao existe; o codigo de usuarios usa `users`.

#### `sqlite_sequence`

Tabela interna do SQLite, usada para sequencias de tabelas que usam `AUTOINCREMENT`. Nao acessar como tabela de dominio.

### Regras e inconsistencias do banco

- `users.email` e unico.
- `avaliacoes.nota` deve ficar entre 1 e 5, conforme CHECK.
- Um usuario nao pode repetir o mesmo favorito para a mesma receita, conforme UNIQUE composto.
- Exclusao de receita deve cascatar para ingredientes, preparo, avaliacoes e favoritos, se foreign keys estiverem ativas.
- Exclusao de categoria deve deixar `receitas.categoria_id` nulo, se foreign keys estiverem ativas.
- `foreign_keys` nao e ativado explicitamente por `get_connection()`.
- `avaliacoes` e `favoritos` apontam para `usuarios`, mas `users` e a tabela real usada pelo cadastro/login.
- As tabelas de receitas usam `INT AUTO_INCREMENT PRIMARY KEY`, enquanto `users` usa `INTEGER PRIMARY KEY AUTOINCREMENT`. Nao presumir que o autoincremento das tabelas de receitas funcione como no MySQL.
- `create_tables()` cria somente `users`; ele nao cria o restante do esquema.
- O repositorio de receitas pressupoe que as tabelas de receitas ja existam.

## API e rotas publicadas

As rotas efetivamente registradas no FastAPI sao:

### `GET /`

Renderiza `index.html`. Coloca `request.session.get("user")` no contexto para mostrar o estado de login.

### `GET /login`

Renderiza `login.html`. Le o query parameter opcional `error`, usado para mensagens `invalid` e `registered`.

### `POST /login`

Recebe formulario:

- `email`: obrigatorio;
- `senha`: obrigatorio.
- `next_url`: opcional, caminho interno para retorno apos login.

Busca o usuario por e-mail, rejeita usuario inexistente/inativo ou senha incorreta e redireciona para `/login?error=invalid`. Em sucesso, salva na sessao `id`, `nome` e `email` e redireciona para `next_url` somente quando ele comeca com `/` mas nao com `//`; caso contrario, redireciona para `/`.

### `POST /logout`

Limpa toda a sessao e redireciona para `/`.

### `GET /cadastro`

Renderiza `cadastro.html`. Le o query parameter opcional `error`; `error=email` exibe e-mail duplicado.

### `POST /register`

Recebe formulario:

- `nome`: obrigatorio;
- `email`: obrigatorio;
- `senha`: obrigatorio;
- `data_nascimento`: obrigatorio, recebido na rota como `str`;
- `telefone`: opcional no backend, embora o campo seja `required` no HTML atual;
- `nivel`: obrigatorio.

Cria um `User`, gera hash bcrypt da senha e insere em `users`. `sqlite3.IntegrityError` e tratado como e-mail duplicado e redireciona para `/cadastro?error=email`. Sucesso redireciona para `/login?error=registered`.

### `GET /receitas`

Query parameters:

- `titulo`: string opcional;
- `categoria_id`: string opcional; somente valores numericos sao convertidos para inteiro;
- `dificuldade`: string opcional.

Consulta categorias, dificuldades distintas, resultados filtrados quando existe filtro, receitas recentes e receitas avaliadas. Renderiza `receitas.html`.

Filtros:

- titulo usa `LIKE` com `%texto%`;
- categoria usa igualdade em `receitas.categoria_id`;
- dificuldade usa comparacao case-insensitive com `LOWER`.

### `GET /receita/{recipe_id}`

Busca uma receita por ID e renderiza `receita.html`. Quando nao encontra a receita, retorna a mesma pagina em estado "Receita nao encontrada" com status HTTP 404. Quando encontra, carrega receita, categoria, media/quantidade de avaliacoes, ingredientes, passos de preparo e reviews.

### `POST /receita/{recipe_id}/avaliacoes`

Recebe formulario:

- `nota`: obrigatorio, inteiro entre 1 e 5;
- `comentario`: opcional, padrao vazio.

Exige sessao. Usuario nao autenticado e redirecionado para `/login?next=/receita/{recipe_id}`. Receita inexistente retorna 404. Nota fora de 1 a 5 retorna 422. Em sucesso, insere em `avaliacoes` e redireciona para `/receita/{recipe_id}#avaliacoes`.

### Rotas automaticas

FastAPI tambem expoe, por padrao, `GET /openapi.json`, `GET /docs`, `GET /docs/oauth2-redirect` e `GET /redoc`.

### Endpoint definido mas nao publicado

`src/app/routers/users.py` define `POST /users/` com `UserCreate`, mas `users.router` nao e incluido em `src/app/main.py`. Portanto, ele nao aparece no OpenAPI atual e nao esta disponivel pela aplicacao.

Mesmo se incluido, existe uma incompatibilidade: `UserCreate` possui `senha`, enquanto `register_user()` espera um objeto com `senha_hash`. Esse endpoint nao deve ser usado sem corrigir esse contrato.

## Frontend

### Home (`index.html`)

- HTML com CSS inline.
- Fonte `Pacifico` para titulos e `Nunito` para texto.
- Paleta creme, coral, laranja, amarelo e marrom.
- Header com logo e estado de sessao.
- Hero com CTA para `/receitas`.
- Categorias visuais estaticas: Doces, Salgados, Bebidas, Festas, Saudavel e Kids.
- Seis cards estaticos: Bolo da Princesa, Pizza Ninja, Salada da Floresta, Hamburguer Cartoon, Cupcake Magico e Rosquinha do Homer.
- Metricas `200+`, `50k` e `4.9` sao texto fixo, nao consultas ao banco.
- Link `Ver categorias` aponta para `#`.
- Botoes `Ver Receita` sao visuais e nao possuem navegacao de detalhe.
- O header/search da versao atualmente alterada removeu o formulario de busca que existia no commit base; documentar e manter essa alteracao local.

### Login e cadastro

- Paginas centradas em cards responsivos.
- Usam animacoes de blobs e emojis flutuantes.
- O login diz “Email ou Telefone”, mas o input e `type=email`, chama-se `email` e o backend aceita somente e-mail.
- O link “Esqueceu a senha?” aponta para `#`.
- O cadastro exige telefone no HTML, embora a rota aceite telefone opcional.
- Termos de uso apontam para `#`.

### Explorar receitas (`receitas.html`)

- Usa `src/app/static/css/receitas.css`.
- Mostra saudacao/sair quando ha sessao e entrar/criar conta quando nao ha.
- Possui filtro de titulo, categoria e dificuldade.
- Renderiza resultados, ultimas receitas e mais bem avaliadas com o partial `recipe_cards.html`.
- Imagens de receita vem de `recipe.imagem`; sem imagem, mostra emoji.
- Os cards atualmente sao links para `/receita/{id}` por meio de `url_for('receita', recipe_id=recipe.id)`.
- A versao atualmente alterada removeu o formulario de busca do header, mas manteve o formulario principal de filtros.

### Partial `recipe_cards.html`

Espera objetos com campos `id`, `titulo`, `descricao`, `imagem`, `tempo_preparo`, `dificuldade`, `categoria_nome` e, opcionalmente, `media_avaliacoes`. Cada card e um link para a rota de detalhe. Mostra estado vazio quando a lista nao possui itens.

### Detalhe de receita (`receita.html`)

Usa `src/app/static/css/receita.css` junto com `receitas.css`. Mostra foto, categoria, dificuldade, tempo, descricao, media e quantidade de avaliacoes, ingredientes, passos e reviews. Para usuarios autenticados exibe o formulario de avaliacao; para visitantes exibe link de login com `next`.

### Prototipo `src/tests/paginareceitas.html`

E uma pagina standalone de detalhe do “Donut do Homer Simpson”. Nao usa dados do backend. Inclui:

- navbar e busca apenas visuais;
- modal de login/cadastro;
- ingredientes e passos escritos diretamente no HTML;
- estrelas de avaliacao simuladas em JavaScript;
- comentarios simulados em JavaScript;
- upload local de imagens com preview;
- lightbox de imagens;
- estado `AUTH` fixo e editavel no script.

O JavaScript altera somente o DOM local do prototipo. Os comentarios desse prototipo nao sao persistidos no SQLite. Isso e separado do fluxo real de avaliacao da pagina `receita.html`, que grava nota/comentario na tabela `avaliacoes`.

## Autenticacao e autorizacao

- Cadastro e login sao feitos por formularios HTML.
- Senhas sao armazenadas como hash bcrypt em `users.senha_hash`.
- Login rejeita usuario inexistente, inativo ou com senha invalida.
- A sessao e armazenada pelo `SessionMiddleware` do Starlette e contem apenas `id`, `nome` e `email`.
- Nao ha dependencia de autenticacao em `dependencies.py`.
- Nao ha verificacao de sessao nas rotas de receitas.
- Nao ha papeis/permissoes implementados, apesar de `users.nivel` existir.
- Nao ha protecao CSRF aparente.
- A chave de sessao esta hardcoded e deve ser tratada como problema de seguranca antes de qualquer uso real.
- O projeto nao implementa recuperacao de senha, confirmacao de e-mail ou politica de complexidade de senha.

## Fluxos principais

### Inicializacao

1. O modulo cria `FastAPI`.
2. O lifespan chama `create_tables()`.
3. `create_tables()` garante somente `users`.
4. Static files sao montados em `/static`.
5. `pages.router` e `auth.router` sao registrados.

### Cadastro

1. Usuario acessa `GET /cadastro`.
2. Formulario envia `POST /register`.
3. `auth.register()` cria `User`.
4. `user_service.register_user()` gera hash bcrypt.
5. `user_repository.create_user()` executa INSERT em `users`.
6. Sucesso redireciona para login; e-mail duplicado volta ao cadastro com erro.

### Login

1. Usuario envia e-mail/senha e, opcionalmente, `next_url` para `POST /login`.
2. Repositorio executa `SELECT * FROM users WHERE email = ?`.
3. Servico verifica `ativo` e bcrypt.
4. Sucesso grava dados minimos na sessao e volta para `next_url` interno ou `/`.

### Receitas

1. `GET /receitas` normaliza os filtros.
2. O router consulta categorias e dificuldades.
3. Se houver filtros, consulta receitas com clausulas parametrizadas.
4. Busca receitas recentes.
5. Busca receitas avaliadas usando `INNER JOIN avaliacoes`, `AVG` e `COUNT`.
6. Renderiza cards Jinja2.

Como o banco atual tem zero receitas e zero avaliacoes, as secoes de receitas mostram estado vazio. Se as tabelas de receitas nao existirem em um banco novo, a rota falha porque `create_tables()` nao as cria.

## Regras de negocio observadas

- E-mail de usuario deve ser unico.
- Usuario inativo nao pode fazer login.
- Senha nunca deve ser comparada em texto puro durante o fluxo normal; deve passar por bcrypt.
- Nota de avaliacao deve estar entre 1 e 5 no esquema do banco.
- Um par usuario/receita so pode aparecer uma vez em favoritos.
- Receitas podem nao ter categoria, pois `categoria_id` e opcional.
- Filtros de titulo sao parciais e de dificuldade sao case-insensitive.
- O ranking considera apenas receitas que possuem avaliacao, por usar `INNER JOIN`.

## Padroes e convencoes

- Imports absolutos a partir do pacote `app` (`from app...`).
- Funcoes e variaveis em `snake_case`.
- Classes de modelo em `PascalCase`.
- Tabelas e colunas do banco em minusculas com underscore.
- Rotas e nomes de templates em minusculas, com `/cadastro`, `/receitas` e `/register`.
- SQL usa placeholders `?` para parametros de consulta.
- Repositorios abrem uma conexao por operacao. `recipe_repository._fetch_all()` fecha conexao com `finally`; `user_repository` fecha manualmente.
- Respostas de formularios de autenticacao usam `RedirectResponse` com status 303.
- Templates usam `url_for` para endpoints e static files em varios pontos.
- CSS combina variaveis customizadas, gradientes, cards arredondados e animacoes.
- Nao alterar arquivos `__pycache__` manualmente; sao artefatos gerados.

## Como adicionar ou alterar funcionalidades

Ao trabalhar neste projeto:

1. Primeiro confirme se a funcionalidade deve ser dinamica no backend ou apenas visual no template.
2. Para uma nova pagina, crie/ajuste o router, template e CSS e registre o router em `src/app/main.py`.
3. Para dados persistidos, altere o esquema SQLite e o repositorio de forma coordenada; nao presuma que `create_tables()` atual cria as tabelas de receitas.
4. Mantenha os nomes dos campos coerentes entre formulario, parametros `Form`, modelo, service, repository e coluna SQL.
5. Antes de usar `avaliacoes` ou `favoritos`, resolva a referencia `usuarios` versus `users` e decida como migrar o banco existente.
6. Ao adicionar autenticacao a uma rota, use uma dependencia real de sessao; atualmente `dependencies.py` esta vazio.
7. Ao adicionar rotas API, inclua explicitamente o router em `src/app/main.py` e valide o contrato Pydantic/service.
8. Evite colocar conteudo que deveria vir do banco como estatica em `index.html`.
9. Nao remova a compatibilidade com a execucao a partir da raiz sem revisar o `sys.path` de `main.py`.
10. Teste cadastro, login, logout e `/receitas` depois de alterar banco ou autenticacao.

## Cuidados para nao quebrar o projeto

- Nao renomear `users` para `usuarios` sem atualizar repository, servico, rotas e dados existentes.
- Nao trocar `senha_hash` por `senha` no modelo sem ajustar o servico e o repository.
- Nao remover `python-multipart`; os endpoints usam `Form`.
- Nao remover `itsdangerous`; `SessionMiddleware` depende dele.
- Nao esquecer `PYTHONPATH=src` ao executar `app.main:app` pela raiz.
- Nao confiar nas tabelas de receitas serem criadas automaticamente; elas ja existem no banco atual, mas nao sao criadas pelo codigo.
- Nao ativar foreign keys sem primeiro corrigir `usuarios` em `avaliacoes`/`favoritos` e validar os dados existentes.
- Nao expor `senha_hash` em resposta ou template.
- Nao tratar o prototipo de `src/tests/paginareceitas.html` como funcionalidade persistente.
- Nao substituir o SQLite sem atualizar o caminho fixo e os placeholders SQL.
- Ao editar templates, lembrar que `index.html` tem CSS inline e `receitas.html`/login/cadastro usam CSS externo.

## Integracoes externas

- Google Fonts e carregado pelos templates.
- O logo e local em `src/app/static/img/logo5.png`.
- Nao foram identificadas APIs externas, servicos de e-mail, armazenamento de imagens, pagamentos ou provedores de autenticacao.

## Problemas conhecidos e limitacoes

1. `create_tables()` cria apenas `users`.
2. O banco possui tabelas de receitas, mas elas usam declaracoes de autoincremento com formato nao idiomatico para SQLite.
3. `avaliacoes.usuario_id` e `favoritos.usuario_id` referenciam `usuarios`, tabela inexistente; a tabela usada pela aplicacao e `users`.
4. Foreign keys nao sao ativadas explicitamente.
5. O endpoint `/users/` nao e registrado.
6. O endpoint `/users/` tambem possui incompatibilidade `UserCreate.senha` versus `register_user()` esperando `senha_hash`.
7. Nao ha CRUD de receitas.
8. Nao ha CRUD para cadastro, edicao ou exclusao de receitas.
9. Nao ha persistencia de favoritos.
10. Comentarios do prototipo estatico nao sao persistidos; comentarios enviados na pagina dinamica sao armazenados em `avaliacoes`.
11. Home, categorias, estatisticas e cards da home sao estaticos.
12. Busca que existia no header foi removida nas alteracoes locais atuais de `index.html` e `receitas.html`; o filtro principal de `/receitas` continua presente.
13. O formulario e as mensagens dizem “Email ou Telefone”, mas o backend implementa somente e-mail.
14. Chave de sessao esta hardcoded com valor inseguro de exemplo.
15. `.env` existe, mas nao e utilizado.
16. Nao ha testes automatizados identificados.
17. O prototipo de detalhe usa caminho de imagem `/mnt/user-data/uploads/...`, externo ao repositorio e com fallback para emoji; nao e parte do fluxo servido.
18. README da raiz esta incompleto e em UTF-16 LE; `src/README.md` esta vazio.
19. O aviso observado ao usar Passlib com bcrypt sobre `_bcrypt.__about__.__version__` pode aparecer no ambiente, embora o hash e a verificacao tenham funcionado no teste realizado.

## Comandos uteis

```bash
# ativar ambiente
cd ~/pcs
source .venv/bin/activate

# instalar dependencias
python -m pip install -r src/requirements.txt

# iniciar aplicacao
PYTHONPATH=src uvicorn app.main:app --reload

# iniciar sem ativar venv
PYTHONPATH=src .venv/bin/uvicorn app.main:app --reload

# verificar tabelas
cd ~/pcs/src
../.venv/bin/python check_db.py

# esquema e integridade
cd ~/pcs
sqlite3 src/data/app.db '.schema'
sqlite3 src/data/app.db 'PRAGMA integrity_check;'

# rotas/documentacao durante execucao
# http://127.0.0.1:8000/docs
# http://127.0.0.1:8000/openapi.json

# conferir working tree
git status --short --untracked-files=all
```

## Fonte de verdade e conflitos

Quando houver conflito entre documentacao antiga e comportamento real, priorizar nesta ordem:

1. codigo atualmente carregado e rotas publicadas;
2. esquema atual de `src/data/app.db`;
3. templates e estilos atuais;
4. `src/requirements.txt`;
5. README e `banco_de_dados.txt`.

O projeto atualmente tem conflitos documentados entre codigo, banco e prototipos. Nao resolver esses conflitos por suposicao; registrar a decisao e validar com um teste ou migracao explicita antes de alterar o funcionamento.
