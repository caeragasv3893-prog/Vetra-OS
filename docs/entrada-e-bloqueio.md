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

## Controlos no ecrã de entrada

O fundo vem da arte pública instalada com o sistema, nunca da pasta pessoal ou de uma janela de outra sessão. O campo de entrada recebe o foco imediatamente. A identificação é manual: não se revela uma lista de contas. No bloqueio, a conta sugerida vem do LightDM; não equivale a autenticação e não dispensa o PAM.

- Usa **Enter** ou a seta do campo para continuar; após uma recusa, **Enter** na ação de repetir. No início de sessão podes escolher outra conta. Questões adicionais de PAM são apresentadas como texto, sem assumir que toda a pergunta pede uma palavra-passe.
- **F8** ou o botão de movimento muda de imediato a animação do greeter atual. Para a tornar reduzida por omissão para todo o sistema, o administrador pode criar `/etc/vetra/reduce-motion`. Não se abre a pasta pessoal de nenhuma conta antes de autenticar.
- A distribuição do teclado é lida do X11 pelo LightDM. O seletor oferece apenas disposições disponíveis e verifica o resultado após a alteração. O aviso **Caps Lock ativado** só aparece num campo de segredo quando o servidor gráfico confirma o estado.
- No início de sessão, o menu de energia só mostra ações permitidas pelo LightDM. Reiniciar e desligar exigem uma segunda confirmação, com **Cancelar** selecionado por omissão. O bloqueio não expõe estes atalhos de energia.
- Não se desenha uma transição fictícia para o desktop. Só o LightDM abre ou retoma uma sessão depois do resultado da autenticação.

No bloqueio, a hora é desenhada em vetor sobre a imagem pública, com algarismos de largura estável. O cadeado ao lado da data distingue a retoma do primeiro início de sessão. O botão **Aa** dá acesso ao traço forte e ao alto contraste (**F9**). O modo de profundidade opcional (**F7**) mantém o relógio por trás do relevo do fundo e apresenta apenas o mês civil quando há espaço. Não consulta eventos, mensagens nem multimédia. A palavra-passe recebe o foco desde o início.
