# Loja e manutenção de pacotes
A Loja lista programas gráficos identificados pelas etiquetas Debian Packages, não por uma lista local de executáveis. A imagem contém um índice compacto gerado imediatamente depois de o APT verificar os repositórios na construção. As descrições são as do distribuidor, por isso podem estar em inglês. Os tamanhos indicam apenas o pacote selecionado, sem dependências.
 
- **Explorar** mostra o catálogo offline. **Instaladas** consulta o estado instalado do dpkg (não a existência de um binário no PATH). A pesquisa encontra também resultados fora das primeiras 180 entradas.
- **Sincronizar** contacta os repositórios configurados, valida os índices com o APT e volta a criar o catálogo. Não instala aplicações. Numa sessão Live nova é necessário sincronizar antes de pedir um plano de instalação.
- **Instalar, remover e atualizar** exigem rever o plano real do APT e confirmar. O sistema volta a verificá-lo sob a autoridade administrativa normal; o código não adiciona permissões sudo. O botão de terminal, se necessário, delega a credencial ao sudo do sistema. Uma operação não concluída não é registada como instalação bem-sucedida.
- **Remover** está disponível só para aplicações inicialmente instaladas através da Loja. Dependências que precisassem da aplicação não são removidas em cascata. Não são feitas purgas nem autorremoções. As atualizações conservadoras podem manter alguns pacotes na versão atual.
- **Recuperação** permite auditar dpkg/APT, rever uma reparação sem remoções, ler o histórico APT e exportar o inventário de versões anterior à última operação. Não existe reversão automática do sistema. A aplicação Cópias trata ficheiros pessoais, não substitui imagens do sistema.
- **Live e instalado:** o APT altera o ambiente em execução. Na sessão Live comum os pacotes desaparecem ao reiniciar; o disco de dados pessoais não é uma instalação de sistema. A atualização de pacotes não substitui a imagem ISO nem muda de versão a shell Vetra que foi copiada diretamente para a imagem.

[Debian: apt-get](https://manpages.debian.org/trixie/apt/apt-get.8.en.html) · [dpkg-query](https://manpages.debian.org/trixie/dpkg/dpkg-query.1.en.html).

