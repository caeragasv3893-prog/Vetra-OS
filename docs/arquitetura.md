# Vetra Native

A partir da versão 0.6, o ambiente é implementado neste projeto. A ISO da série 0.5 continua disponível nas versões anteriores para comparação.

## Arranque

1. A [receita Debian](../live/base/Dockerfile) instala o kernel, initramfs, live-boot, drivers, ferramentas de rede, Xorg, Python e bibliotecas. [build.sh](../live/build.sh) instala os ficheiros próprios, inspeciona os pacotes, cria o SquashFS e prepara o catálogo BIOS e UEFI com GRUB.
2. O sistema Live mantém as escritas em RAM. O serviço getty inicia a conta local de teste na primeira consola virtual. O perfil do utilizador executa startx diretamente.
3. [vetra-session](../live/root/usr/local/bin/vetra-session) escolhe o teclado português, atualiza o ambiente da sessão, inicia o Vetra WM e espera que o gestor responda antes de abrir o painel e o fundo.
4. [wm.py](../live/root/usr/local/share/vetra/wm.py) recebe pedidos de mapeamento e configuração de janelas no X11. Mantém a ordem das janelas, o foco, as posições antes de maximizar e o estado minimizado. Publica os identificadores e a área útil na janela raiz usando EWMH.
5. [shell.py](../live/root/usr/local/share/vetra/shell.py) apresenta o ambiente de trabalho, o relógio, os atalhos, a lista de aplicações ativas e os controlos rápidos. Usa a área de 52 píxeis reservada pelo gestor. [lake.py](../live/root/usr/local/share/vetra/lake.py) desenha o fundo Lago.
6. [window.py](../live/root/usr/local/share/vetra/window.py) implementa a barra de título, os botões e as pegas de redimensionamento nas janelas Vetra. [art.py](../live/root/usr/local/share/vetra/art.py) contém os ícones vetoriais. As janelas usam decoração do lado da aplicação. Não há compositor ou decorações gerais para programas externos.

## Aplicações

- [Ficheiros](../live/root/usr/local/share/vetra/files.py) utiliza o modelo de ficheiros do Qt e preserva o histórico e o filtro por separador.
- [Aplicações Vetra](../live/root/usr/local/share/vetra/apps.py) coloca cada janela num processo próprio. A abertura de ficheiros escolhe uma aplicação por extensão. A aplicação Notas usa escrita atómica e confirmação ao fechar um documento alterado.
- [Terminal](../live/root/usr/local/share/vetra/console.py) liga uma pseudoconsola à shell Bash ou ao atualizador. O pyte interpreta comandos de terminal. O suporte de cor e histórico visual ainda é limitado.
- O navegador inclui navegação e pesquisa, com o motor Qt WebEngine. O leitor usa Qt Multimedia e a visualização de PDF usa Qt PDF. Os serviços de som e ligação são PipeWire e NetworkManager.

## Validação

O manifesto de pacotes acompanha cada versão. A compilação falha se encontrar os pacotes de ambientes predefinidos bloqueados na receita. O [teste em QEMU](../live/test-vm.sh) inicia a ISO com BIOS, 4 GB de memória, duas CPUs, sem rede e sem disco. Envia Ctrl+Esc e Enter e guarda capturas reais. O [teste dentro da VM](../live/root/usr/local/share/vetra/vm-check.sh) só é iniciado quando o identificador de produto da máquina é VetraCI. Confirma o gestor de janelas, as pastas da sessão, a alternância de foco, o encaixe, a maximização, a minimização e a abertura de aplicações.

A presença de uma entrada UEFI é verificada no catálogo da ISO. O teste não valida o arranque UEFI, o VirtualBox, a reprodução de todos os formatos, a navegação na Internet nem a atualização de pacotes em rede. A sessão tem privilégios de administração local sem palavra-passe e destina-se a uma VM descartável.

## Pesquisa de referência

Revimos a árvore do [WildOS](https://github.com/wildorigins/wildos/tree/10d1c3bf889b18f22bcd5d59c9a6263e5ae6280d) e as capturas publicadas no projeto. Os pontos de referência mais relevantes foram os seguintes.

| Ficheiros de referência | Observação que orientou o Vetra |
| --- | --- |
| `build-iso.sh`, `build/build.sh`, `build/iso/make-iso.sh` | Separar a preparação do Linux da montagem da imagem e dos testes. |
| `packages/wildos-live/files/session/live-session` e `live-language` | Decidir o tipo de sessão e a língua antes de iniciar o ambiente. |
| `packages/wildos-shell/panel/Panel.qml` e o layout JavaScript em `wildos-branding` | Reservar a margem inferior para uma barra contínua com aplicações centradas e controlos à direita. |
| `org.wildos.start/contents/ui/main.qml` e as capturas em `docs/assets` | Separar pesquisa, aplicações fixadas e atalhos para pastas e energia. |
| `packages/wildos-base/files/apt/wildos.sources` | Separar as atualizações de pacotes da distribuição das imagens. A base do Vetra usa os repositórios Debian. |

O Vetra usa o WildOS como referência visual. A compilação utiliza os repositórios Debian e o código Vetra. As capturas são da própria VM.
