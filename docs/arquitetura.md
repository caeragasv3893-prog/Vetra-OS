# Arquitetura do Vetra Live

## De onde vem o sistema

A entrada da compilação é `debian:trixie-slim`. A receita em [live/base](../live/base/) instala o kernel amd64, o initramfs com live-boot, a sessão gráfica, o áudio, a rede e as aplicações. Não é preciso obter uma ISO do WildOS ou as versões antigas do Vetra.

1. O Docker exporta o sistema de ficheiros. A chave da cache inclui a receita, a lista de pacotes e a revisão definida no repositório.
2. [build.sh](../live/build.sh) aplica a árvore `live/root/`, verifica o Python, guarda a lista de pacotes e cria o sistema comprimido SquashFS.
3. O GRUB carrega o kernel e o initramfs. O live-boot usa o sistema comprimido como base e mantém as escritas em memória.
4. O SDDM inicia a sessão Plasma X11 do utilizador local. O arranque automático do KDE executa `vetra-session`.
5. O processo [shell.py](../live/root/usr/local/share/vetra/shell.py) configura o fundo por D-Bus, substitui o painel inicial da sessão Live e reserva 52 píxeis na margem inferior. Consulta as propriedades EWMH do X11 para acompanhar as janelas. O KWin gere o foco, o posicionamento e a composição.
6. O gestor [Ficheiros](../live/root/usr/local/share/vetra/files.py) usa o modelo de ficheiros do Qt. Cada separador guarda a sua posição, histórico e filtro. A abertura de documentos é delegada nas aplicações do sistema.

## Pesquisa de referência

Revimos a árvore do [WildOS](https://github.com/wildorigins/wildos/tree/10d1c3bf889b18f22bcd5d59c9a6263e5ae6280d) e as capturas publicadas no projeto. Os pontos de referência mais relevantes foram os seguintes.

| Ficheiros de referência | Observação que orientou o Vetra |
| --- | --- |
| `build-iso.sh`, `build/build.sh`, `build/iso/make-iso.sh` | Separar a preparação do Linux da montagem da imagem e dos testes. |
| `packages/wildos-live/files/session/live-session` e `live-language` | Decidir o tipo de sessão e a língua antes de iniciar o ambiente. |
| `packages/wildos-shell/panel/Panel.qml` e o layout JavaScript em `wildos-branding` | Reservar a margem inferior para uma barra contínua com aplicações centradas e controlos à direita. |
| `org.wildos.start/contents/ui/main.qml` e as capturas em `docs/assets` | Separar pesquisa, aplicações fixadas e atalhos para pastas e energia. |
| `packages/wildos-base/files/apt/wildos.sources` | Separar as atualizações de pacotes da distribuição das imagens. A base do Vetra usa os repositórios Debian. |

O Vetra não importa o painel, os pacotes, o código de arranque, o repositório APT ou os recursos gráficos do WildOS. As imagens em `docs/` são capturas da VM Vetra. O fundo é desenhado pelo módulo [lake.py](../live/root/usr/local/share/vetra/lake.py) e os ícones gerais são do tema Breeze ou das aplicações instaladas.

## O que se testa

O [teste de arranque](../live/test-vm.sh) cria uma VM QEMU sem disco nem rede, arranca o DVD em modo BIOS, espera pelo painel, envia Ctrl+Esc e Enter e verifica os sinais de arranque do ambiente e de Ficheiros. O catálogo da ISO é inspecionado para confirmar que inclui uma entrada UEFI. Não há teste de arranque UEFI neste fluxo.

Um resultado positivo não valida o áudio, o acesso à rede, aceleração 3D, o VirtualBox nem todas as aplicações. Para uma segunda verificação manual, experimenta criar uma pasta, filtrar os itens, abrir outro separador, alternar entre janelas e ligar o adaptador de rede em modo NAT. Antes de reiniciar, copia para fora da VM tudo o que quiseres conservar.
