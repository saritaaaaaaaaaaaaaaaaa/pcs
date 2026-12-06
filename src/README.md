# Dependências do projeto

Instale os pacotes Python com `python -m pip install -r src/requirements.txt`, a partir da raiz do projeto.

O envio de fotos de perfil também requer o ImageMagick 7 e o comando `magick` disponíveis no PATH do servidor. As fotos são limitadas a 5 MB no envio e convertidas em JPEG de 512 × 512 pixels, com corte central.
