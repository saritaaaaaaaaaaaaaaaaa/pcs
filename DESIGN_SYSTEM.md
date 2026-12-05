# Sabor PC’s — sistema visual

O arquivo `src/app/static/css/design-system.css` concentra os tokens e componentes compartilhados. Use-o depois dos estilos específicos da página. As variáveis de cor são `--white` (#fff), `--cream` (#fff9f5), `--rose` (#fceef0), `--coral` (#c97888), `--yellow` (#f6d094) e `--brown` (#4a3531). `--coral-dark` é uma variação mais escura para texto e botões acessíveis.

Títulos usam Playfair Display; texto e controles usam DM Sans, com fontes de reserva. Cabeçalho e rodapé estão nos partials `partials/header.html` e `partials/footer.html`. Componentes compartilhados incluem `.btn`, `.btn-primary`, `.btn-outline`, `.wordmark`, `.kicker`, `.recipe-card`, `.recipes-grid`, `.empty-state` e os estilos de formulário. Reaproveite-os em novas telas e passe `user` ao template do cabeçalho.

As imagens `sabor-hero.png` e `sabor-historias.png` foram geradas para a página inicial. Os destaques consultam as receitas avaliadas do banco; a seção de histórias é uma apresentação para conteúdo futuro.

A paleta foi ampliada com tons pastéis `--mint`, `--lavender`, `--peach`, `--butter` e `--pink`. A marca usa `.brand-sabor` e `.brand-pcs`; as imagens recortadas do início são `sabor-mesa.png` e `sabor-desenhos.png`. Animações respeitam `prefers-reduced-motion`.

A identidade usa Nunito para textos e Fredoka para títulos arredondados. Os tons pastéis de verde, azul, lavanda, pêssego, baunilha e rosa são compartilhados em `design-system.css`. O banner atual da seção de desenhos está em `sabor-desenhos.png`.
