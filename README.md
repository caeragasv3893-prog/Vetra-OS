# Vetra OS

**Vetra OS 0.17.0 Live** arranca diretamente no Vetra Desktop. O gestor de janelas, a barra, o menu Iniciar e as aplicações são desenvolvidos neste repositório. A base usa Linux, pacotes Debian 13, Xorg e Qt 6. A sessão funciona sem KDE, GNOME ou outro ambiente de trabalho pré-instalado.

## Nesta versão

- **Pesquisa global:** toca e larga **Super** (ou usa **Super + Espaço**) e escreve o nome de uma aplicação, janela, ficheiro ou definição. **Enter** abre o resultado; **Esc** regressa à janela anterior. Os atalhos como **Super + I** continuam independentes. A pesquisa por ficheiros usa os nomes locais, não o conteúdo.
- **Música no painel do topo:** a notch fica discreta em repouso. Com reprodução ativa mostra ondas animadas; ao abrir, apresenta o leitor e os controlos disponíveis na sessão. Em pausa e com movimento reduzido as ondas ficam quietas. Não se mostram dados de música no ecrã bloqueado.
- **Retoma de sessão:** o relógio passa a ser maior e centrado. A data e a hora adaptam o contraste à imagem pública do ecrã de entrada. O fundo continua nítido ao escrever; a animação não atrasa a palavra-passe. **F8** reduz o movimento.
- **Vidro ótico (experimental):** ativa em **Definições → Personalização → Vidro ótico experimental**. A refração local usa o compositor privado incluído na imagem e exige GLX acelerado. Está desligada por omissão; se o equipamento não cumprir os requisitos, o Vetra mantém a composição normal. Contraste elevado, superfícies sólidas ou movimento reduzido têm prioridade. [Âmbito e requisitos](tools/optics-v6/README.md).
- **Hardware:** a imagem passa a incluir as dependências do NetworkManager para Wi-Fi e um [perfil de firmware Debian](docs/Firmware.md). Incluir os pacotes não certifica o funcionamento no teu modelo.

## Visão geral

Abre a Visão geral com **Ctrl + Esc** ou o botão Vetra. Arrasta uma aplicação para Pessoal, Trabalho ou Estúdio para a abrir nesse ambiente. Clica numa pré-visualização para mudar de ambiente. Os ícones mostram as aplicações que estão abertas em cada um.

Escreve para encontrar aplicações, janelas e ficheiros recentes. Usa as setas e Enter para abrir o resultado escolhido. Page Up e Page Down percorrem as páginas. Esc limpa a pesquisa ou fecha a vista. Os atalhos Ctrl + 1, 2 e 3 funcionam dentro desta vista.

Em Ficheiros, a barra de localização mostra a pasta atual. Ctrl + L permite escrever um caminho. O botão + junto à pesquisa cria uma pasta ou nota. As ações de seleção aparecem no rodapé.

## Aparência

O Vetra abre com o tema Pérola e o fundo Luz. Escolhe Noite para a variante escura Eclipse. Seda, Giz e outros fundos estão disponíveis na galeria. Os fundos definidos pelo utilizador têm prioridade. Para voltar à seleção automática usa **Definições → Fundo → Usar o fundo do tema**.

O menu Vetra fica no topo esquerdo e o Dock no fundo. **Ctrl+Esc** abre a Visão geral; **Super+Espaço** abre a pesquisa e **Super+1/2/3** muda de ambiente. O canto superior direito reúne os avisos, os controlos rápidos e o calendário. Em **Personalizar → Aparência → Reduzir movimento** podes desligar as animações de entrada, as transições e a elevação dos ícones.

### Novidades da 0.16

- Dock inferior, menus no topo, controlo e notificações redesenhados, novos ícones vetoriais e janelas com cantos contínuos.
- Os ícones da Dock ampliam-se progressivamente sob o cursor, afastando também os vizinhos. O efeito pode ser desativado em Personalizar e respeita Reduzir movimento.
- Em **Definições → Personalização**, escolhe Notch (predefinição) ou Ilha no centro do topo, tamanho e modo de abertura.
- O vidro ao vivo usa o compositor Picom do Vetra para desfocar as janelas reais atrás de superfícies compatíveis. O caminho GLX tenta usar dual-Kawase; quando indisponível, há uma alternativa XRender com Gaussian blur ou superfícies opacas. Não usa capturas do conteúdo de outras aplicações. A opção de superfícies opacas e o alto contraste desativam o efeito; o desempenho depende da aceleração disponível.
- Ficheiros inclui quatro vistas, etiquetas, atalhos, pesquisa recursiva e barra de ferramentas que se adapta à largura da janela.

### Novidades da 0.11

- Dock compacto, com nomes apenas ao passar o rato e grupos de janelas identificados pelo próprio gestor de janelas. Janelas nativas visíveis podem enviar uma miniatura local, em memória; quando não é possível é apresentado o nome, sem captura do ecrã.
- Introdução de materiais alinhados ao wallpaper e de controlos para redução de transparência. O compositor do 0.16 substitui esse efeito de base nas superfícies compatíveis.
- Ícones vetoriais renderizados à escala física necessária, sem alterar a iconografia da 0.10, com estados de janela coerentes.
- Ficheiros ganha uma ficha de informações (Ctrl+I), incluindo tamanho, tipo, data e cópia do caminho. Notas ganha pesquisa (Ctrl+F), guarda ficheiros UTF-8 e deteta alterações externas antes de substituir dados.

### Novidades da 0.14

- Entrada e retoma com o wallpaper Seda a todo o ecrã, campo central nativo, animação das alterações de estado e opção de redução de movimento. Na retoma, relógio integrado na dobra do fundo, com calendário civil sem conteúdo pessoal. Não se mostra o desktop bloqueado.
- Ficheiros ganha navegação clicável por antepassados, barra lateral expansível, favoritos persistentes, pesquisa recursiva e pré-visualização de leitura com Espaço. Esc mantém a seleção.
- As operações de cópia, duplicação, movimento, ZIP e desfazer são efetuadas com proteção contra sobrescrita; não são seguidas ligações durante a pesquisa ou compressão.

### Novidades da 0.13

- O sino no canto superior direito abre as notificações do sistema num painel ancorado, sem aplicação separada. Enter lê, Delete dispensa e Esc fecha. As notificações são recebidas pela API D-Bus; o conteúdo fica oculto quando a sessão instalada está bloqueada ou não pode ser verificada.
- Na instalação, a conta local usa LightDM/PAM. A interface de retoma é independente do primeiro login. O bloqueio nesta revisão destina-se a uma sessão X11 local instalada em QEMU/KVM; VirtualBox e hardware físico não estão certificados. Consulta [entrada e bloqueio](docs/entrada-e-bloqueio.md).
- Corrigida a reserva de espaço das barras com escalas fracionárias e a confirmação de resolução.
- Os testes de compilação verificam a instalação num disco virtual descartável, autenticação incorreta/correta e a continuidade da sessão. As ISO são disponibilizadas só após a aprovação dos testes.

### Novidades da 0.12

- Assistente de instalação offline em disco virtual dedicado **Vetra-Instalar.vdi**, separado do disco pessoal Vetra-Data.vdi. Inclui escolha explícita e confirmação do destino, criação de conta e arranque BIOS/UEFI. Não suporta apagar discos físicos ou discos existentes. Consulta [Instalar](docs/instalar.md).
- Entrada de sessão baseada no LightDM/PAM; a edição Live continua a entrar automaticamente. O bloqueio usa o light-locker e permanece condicionado à validação do ambiente da sessão: [entrada e bloqueio](docs/entrada-e-bloqueio.md).
- Centro de notificações local compatível com a API D-Bus de notificações, estados de leitura e silêncio, Alt+Tab de janelas reais e movimento entre ambientes com Super+Shift+1/2/3.
- Definições nativas com gestão de dispositivos reais e recuperação da resolução após 15 segundos sem confirmação. [Limitações por hardware](docs/HARDWARE.md).
- Loja baseada nos índices Debian autenticados, estado de pacotes real, plano APT e ações de recuperação conservadoras; não é uma reversão automática de todo o sistema. [Pacotes e atualização](docs/Pacotes.md).
- Leitor de PDF com pesquisa e navegação de páginas, arquivo ZIP com seleção, folhas XLSX preservadas, multimédia com fila e editor DOCX com alinhamento. O ambiente redesenha apenas as zonas de widgets que mudam no repouso.

As builds de teste desta branch ficam em **Actions → Vetra Live → Artifacts → Vetra-Live-amd64** após aprovação dos testes automáticos. As Releases correspondem à branch principal.

## Experimentar no VirtualBox

1. Na página [Releases](https://github.com/caeragasv3893-prog/Vetra-OS/releases/latest), transfere a ISO e o ficheiro com o mesmo nome terminado em `.sha256`. Guarda ambos na mesma pasta.
2. Para configurar manualmente, cria uma VM Debian de 64 bits com **4 GB de RAM, 2 CPUs, VMSVGA, 128 MB de vídeo e 3D desligado**. Para guardar a pasta pessoal, liga o Vetra-Data.vdi vazio na primeira sessão e conserva-o nas atualizações. Também podes dispensar o disco. Monta a ISO na unidade ótica e inicia a VM com BIOS.
3. Deixa arrancar a primeira opção. Se o ecrã ficar preto, experimenta o modo de compatibilidade. Usa **Ctrl+Esc** para abrir o menu Iniciar e **Alt+Tab** para mudar de janela.

### Arranque assistido no Windows

Também podes transferir `Test-Vetra.ps1` da mesma versão e executar no PowerShell a partir da pasta das transferências.

```powershell
.\Test-Vetra.ps1 -Iso .\Vetra-OS-0.14.0-Live-amd64.iso -FullScreen
```

O script verifica a soma SHA-256 e cria uma VM sem disco chamada **Vetra Live - Preview**. Se a encontrares já criada por este script, desliga-a antes de mudar de imagem. As outras VMs ficam intactas. A resolução disponível depende do adaptador virtual.

**Sessão de teste.** O utilizador local `vetra` entra automaticamente e pode usar sudo sem palavra-passe. Apenas a pasta pessoal fica guardada entre sessões se ligares o disco de dados. Os pacotes instalados desaparecem ao desligar. Evita anexar discos com dados pessoais. A instalação persistente é um percurso separado e usa apenas o disco virtual dedicado. Ainda não há encriptação de disco, compatibilidade Windows ou reversão automática.

## Atualizar

- **Vetra** — cada alteração ao sistema na branch `main` aciona uma compilação. As imagens que passam nos testes são guardadas nas Releases deste repositório privado. Substitui a ISO com a VM desligada. Podes regressar à anterior da mesma forma.
- **Builds de teste da branch `vetra-mac`** — depois dos testes Live e da instalação BIOS e UEFI, o workflow guarda a ISO num rascunho privado no repositório, com o SHA-256. Não é uma release pública nem uma atualização automática de sistemas já instalados.
- **Windows** — com o repositório descarregado e o GitHub CLI autenticado, executa `.\tools\Update-Vetra.ps1 -StartVM -FullScreen`. O script procura a versão mais recente, guarda cada compilação numa pasta própria em `Downloads\Vetra-Live` e verifica a soma. Sem `-StartVM`, só transfere e verifica.
- **Pacotes Debian** — escolhe **Atualizações** no Iniciar. O terminal mostra as atualizações e pede confirmação antes de as instalar na sessão atual. É necessária uma ligação à rede.

## Ambiente de trabalho



O dock mostra janelas abertas e aplicações fixadas. O lançador inclui pesquisa, atalhos, definições e gestão de energia. Clica nos controlos à direita para abrir os ajustes rápidos. Em Ficheiros, usa Ctrl+T para um separador, Ctrl+L para o caminho e Ctrl+F para pesquisar.

| Atalho | Função |
| --- | --- |
| Ctrl+Esc | Aplicações |
| Alt+Tab | Alternar entre as duas janelas ativas mais recentes |
| Alt+F4 | Fechar a janela |
| Super + ← ou → | Encostar à metade esquerda ou direita |
| Super + ↑ | Maximizar |
| Super + ↓ | Restaurar ou minimizar |
| Super (toque) ou Super + Espaço | Pesquisa global |
| Super + F | Abrir ou fechar o painel de música |
| Super + E, T ou I | Ficheiros, Terminal ou Definições |
| Super + D | Mostrar o ambiente de trabalho ou restaurar janelas |

A tecla **Super** corresponde à tecla Windows. No VirtualBox, clica dentro da VM para capturar o teclado. Usa o botão direito sobre o fundo para personalizar o ambiente. As definições permitem mudar a resolução, escolher uma imagem, ajustar o volume e ativar ou desativar a rede.

Inclui Ficheiros, Navegador, Notas, Imagens, Multimédia, Definições, Terminal, Calculadora, Documentos PDF, Monitor e controlos de atualização. Ecrã é um atalho para Definições. O Navegador utiliza Qt WebEngine, o Terminal utiliza uma pseudoconsola Linux com pyte e as aplicações de documentos e multimédia usam as bibliotecas Qt. São versões iniciais, com menos funções do que as aplicações maduras.

## Compilar e testar

A receita está em [Vetra Live](.github/workflows/live.yml). Podes iniciá-la em **Actions → Vetra Live → Run workflow**. O job de compilação não tem permissão para publicar. O job seguinte valida a soma e cria a versão apenas em `main` com o repositório privado.

Para compilar localmente numa máquina Linux amd64 descartável, instala Docker, zstd, grub-pc-bin, grub-efi-amd64-bin, xorriso, mtools, squashfs-tools, qemu-system-x86 e imagemagick. Executa a partir da raiz.

```bash
docker build --pull -t vetra-base live/base
id=$(docker create vetra-base)
docker export "$id" | zstd -T0 -2 -o base.tar.zst
docker rm "$id"
sudo bash live/build.sh
bash live/test-vm.sh
```

A base comprimida fica em cache no GitHub Actions. Altera a variável de repositório `VETRA_BASE_REVISION` para renovar os pacotes mesmo quando a lista de dependências se mantém. A pasta `out/` contém a ISO, o SHA-256, a lista de pacotes e o script do VirtualBox. As capturas e o registo série ficam em `evidence/`.

O documento de [arquitetura e testes](docs/arquitetura.md) explica a sequência de arranque, os módulos da interface e a pesquisa de referência.

## Origem do projeto

O [WildOS](https://github.com/wildorigins/wildos) serviu de referência visual para a disposição do painel, o lançador e os controlos. A interface Vetra, o símbolo em V, o fundo Lago, a aplicação Ficheiros e a receita de imagem são implementações próprias. Os pacotes Debian, as bibliotecas Qt e os outros componentes de terceiros mantêm as respetivas licenças. Os avisos dos pacotes instalados estão em `/usr/share/doc`. Revê as obrigações de distribuição antes de disponibilizar imagens publicamente.
