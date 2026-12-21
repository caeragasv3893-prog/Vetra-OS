# Entrada no Vetra

**Live:** continua a arrancar diretamente na conta de demonstração. Não tem palavra-passe de sessão e **não oferece bloqueio seguro**. Guardar a pasta pessoal no VDI opcional não altera isso.

**Instalado:** o instalador configura a conta principal com uma palavra-passe e invoca `/usr/local/sbin/vetra-enable-login NOME` no destino. A ativação valida UID, estado da conta e dependências, remove o sudo sem palavra-passe e o autologin exclusivos da imagem live, e ativa o alvo gráfico. Uma consola de recuperação continua a pedir autenticação. O ecrã nativo Vetra conversa com o LightDM; o serviço Debian/PAM decide se a sessão abre. A interface não lê `shadow`, não grava palavras-passe e não tem um modo alternativo que ignore a autenticação.

**Bloquear/retomar:** em X11, o light-locker e o LightDM mudam para o ecrã de autenticação num seat próprio. Não se desenha uma janela por cima de aplicações para simular um bloqueio. Quando estiver validado, **Super+L** pede o bloqueio; `vetra-lock --available` serve para mostrar a ação na interface. Uma resposta do comando só confirma o pedido; não prova por si que o seat foi bloqueado.

## Gate de aceitação num disco de teste descartável

A política candidata não usa um marcador de QA. Só a instalação local LightDM/X11 em QEMU/KVM pode disponibilizar o bloqueio, usando os mesmos executáveis e o mesmo caminho que o teste. A edição só deve ser publicada como tendo bloqueio validado depois de esse teste passar no disco instalado; uma VM VirtualBox ou um PC físico precisam de validação própria. O login com palavra-passe não depende deste filtro de bloqueio.

1. Arrancar **sem ISO** num disco de teste instalado. Confirmar que o LightDM inicia, que a palavra-passe incorreta não abre a sessão e que a correta abre o desktop como a conta instalada (não root). Não registar as credenciais.
2. Não criar ficheiros de autorização nem injetar um simulador do locker. O gestor de sessão verifica o hipervisor, o utilizador e o seat local. A ação só é disponibilizada se o nome de sessão no D-Bus pertencer ao light-locker real da mesma conta e sessão.
3. Abrir uma aplicação e anotar o ID de sessão e o PID. Pressionar **Super+L**. A sessão original deve ficar inativa; a greeter LightDM real deve pedir autenticação. Com palavra-passe incorreta não pode mostrar os dados da sessão; com a correta deve regressar à **mesma** sessão e aplicação.
4. Informar separadamente sobre **BIOS e UEFI**, suspensão/retoma, vários monitores e VirtualBox. Não extrapolar um resultado QEMU para esses cenários. No Live não há bloqueio autenticado.


Integração: [LightDM](https://github.com/canonical/lightdm), [light-locker](https://github.com/the-cavalry/light-locker), [pacote Debian](https://packages.debian.org/trixie/lightdm). A greeter e a composição visual são do Vetra.
