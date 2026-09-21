# Prompt 01 — Criar receita

## Objetivo

Implementar o fluxo completo **Explorar Receitas → Criar Receita → Login (quando necessário) → Formulário → Backend → SQLite → página da receita criada**, respeitando a arquitetura FastAPI + Jinja2 + SQLite e os padrões visuais existentes.

## Plano

1. **Concluído — análise inicial:** ler `AGENTS.md`, inventariar o projeto, revisar frontend, backend, rotas, autenticação, repositórios, templates e estilos, e inspecionar o banco real.
2. **Concluído — migração de esquema:** criar uma migração segura para corrigir as chaves das tabelas de receitas no SQLite, preservando os dados existentes.
3. **Concluído — persistência:** implementar a persistência transacional de receita, ingredientes e etapas no repositório.
4. Criar as rotas protegidas e o formulário responsivo de criação, com validação e mensagens.
5. Adicionar o acesso “Criar Receita” à tela Explorar Receitas e manter o retorno ao destino após login.
6. Testar o fluxo completo em banco temporário, revisar o código e registrar o resultado final.

## Estado inicial observado

- Aplicação monolítica em **FastAPI**, templates **Jinja2**, CSS estático e **SQLite**.
- Banco efetivamente usado: `src/data/app.db`. Não existe arquivo `data.db` no projeto.
- Tabelas reais: `users`, `categorias`, `receitas`, `ingredientes`, `preparo`, `avaliacoes` e `favoritos`.
- O banco contém 6 usuários, 2 categorias e nenhuma receita, ingrediente, etapa, avaliação ou favorito.
- `categorias` e `receitas` usam `INT AUTO_INCREMENT PRIMARY KEY`, sintaxe que não fornece o comportamento correto de chave inteira no SQLite; as duas categorias existentes têm `id` nulo. Isso impede relacionamentos e URLs de receita confiáveis sem migração.
- A estrutura prevista para o novo fluxo já existe: `receitas` possui título, descrição, imagem, tempo, dificuldade e categoria; `ingredientes` possui nome/quantidade; `preparo` possui número/descrição.
- Alterações preexistentes do usuário no working tree foram preservadas.

## Etapa 2 — migração do banco

- Implementada em `src/app/database.py` e chamada pelo ciclo normal de inicialização, depois da criação de `users`.
- Migra somente quando detecta o esquema legado com `INT AUTO_INCREMENT`; em bancos já corrigidos, não executa novamente.
- Reconstrói `categorias`, `receitas`, `ingredientes` e `preparo` com `INTEGER PRIMARY KEY AUTOINCREMENT`, copiando categorias, receitas, vínculos de categoria, ingredientes e passos em uma única transação.
- Não altera `users`, `avaliacoes` ou `favoritos`; a inconsistência preexistente `usuarios` versus `users` não é necessária para o cadastro de receitas e permanece documentada.
- Teste realizado: banco SQLite temporário com IDs legados explícitos e registros relacionados; após a migração, IDs, categoria, ingrediente e passo foram preservados com os novos IDs corretos.
- Alterações no banco real: **nenhuma durante o desenvolvimento**. A migração será aplicada com segurança na próxima inicialização da aplicação.

## Etapa 3 — persistência da receita

- Implementada em `src/app/repositories/recipe_repository.py` a função `create_recipe(...)`.
- Insere a receita, todos os ingredientes e todas as etapas em uma transação SQLite; qualquer erro executa rollback e impede registros parciais.
- Incluída a verificação parametrizada `category_exists(...)` para validar categorias no backend.
- Teste realizado: banco temporário com categoria e tabela de avaliações compatível; a receita criada foi buscada pela página de detalhe com categoria, dois ingredientes e duas etapas na ordem correta.
- Problema encontrado durante o teste: `create_tables()` do projeto continua criando somente `users` e as quatro tabelas do domínio de receita; a tabela `avaliacoes` é uma dependência da página de detalhe, mas já existe no banco real. O teste criou essa tabela explicitamente para reproduzir o banco real, sem alterar o escopo do esquema existente.

## Próxima etapa

Implementar as correções solicitadas pelo cliente: botão de criar receita integrado à tela de receitas; upload múltiplo de imagens; categorias revisadas; regra de uma avaliação por usuário por receita; e validação final dos fluxos em banco real.

## Estado atual da execução

- Releitura de AGENTS.md, prompt01.md, backend e banco concluída.
- Fluxo de criação de receita, upload múltiplo de imagens, categorias e regra de uma avaliação por usuário/receita implementados e validados.
- A migração do banco foi ajustada para lidar com referências legadas de `usuarios`/`receitas_legacy` e evitar duplicidade ao recriar tabelas.
- Os templates e rotas da aplicação foram alinhados ao backend real e ao comportamento de criação, galeria e avaliação.

## Resultado final validado

- Login funcional com sessão e redirecionamento interno.
- Criação de receita persistida em SQLite com ingredientes, etapas e galeria.
- Upload múltiplo de imagens funcionando com até 6 arquivos e 5 MB por imagem.
- Galeria salva em `/static/uploads/recipes/{id}/` e principal carregada em `receitas.imagem`.
- Regra de exclusividade de avaliação por usuário/receita validada: segunda avaliação recebeu `409` e não entrou no banco.

## Status por etapa

1. **Concluído** — análise inicial do projeto, banco e arquitetura.
2. **Concluído** — migração de esquema e correção das referências do banco.
3. **Concluído** — persistência de receitas, ingredientes, etapas e imagem principal.
4. **Concluído** — criação de receita com upload de imagens no formulário.
5. **Concluído** — categoria, filtros e botão de criação integrados ao fluxo de receitas.
6. **Concluído** — regras de avaliação única e testes finais de fluxo.

## Observação final

O projeto encontra-se em estado funcional para os requisitos desta tarefa, com validação prática executada no ambiente correto do projeto (`.venv` + `PYTHONPATH=src`) antes do encerramento.
