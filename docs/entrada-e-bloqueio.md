# Entrada no Vetra

**Live:** continua a arrancar diretamente na conta de demonstração. Não tem palavra-passe de sessão e **não oferece bloqueio seguro**. Guardar a pasta pessoal no VDI opcional não altera isso.

**Instalado:** o instalador configura a conta principal com uma palavra-passe e invoca `/usr/local/sbin/vetra-enable-login NOME` no destino. A ativação valida UID, estado da conta e dependências, remove o sudo sem palavra-passe e o autologin exclusivos da imagem live, e ativa o alvo gráfico. Uma consola de recuperação continua a pedir autenticação. O ecrã nativo Vetra conversa com o LightDM; o serviço Debian/PAM decide se a sessão abre. A interface não lê `shadow`, não grava palavras-passe e não tem um modo alternativo que ignore a autenticação.

**Bloquear/retomar:** em X11, o light-locker e o LightDM mudam para o ecrã de autenticação num seat próprio. Não se desenha uma janela por cima de aplicações para simular um bloqueio. Quando estiver validado, **Super+L** pede o bloqueio; `vetra-lock --available` serve para mostrar a ação na interface. Uma resposta do comando só confirma o pedido; não prova por si que o seat foi bloqueado.

## Gate de aceitação num disco de teste descartável

A imagem não inclui `/etc/vetra/lock-seat-validated`. Sem esse marcador o bloqueio permanece desativado; os testes de widgets ou a simples abertura da greeter não bastam para o certificar.

1. Arrancar **sem ISO**, num disco instalado de teste. Confirmar que o LightDM inicia, que uma palavra-passe incorreta não abre a sessão e que a correta abre o desktop como a conta instalada (não root). Não registar as credenciais.
2. Para avaliar o bloqueio **nessa VM descartável**, criar o marcador de validação como root antes de entrar na sessão de teste. A conta tem de estar num seat LightDM X11 local. Confirmar que `vetra-lock --available` passou; sem o daemon não deve passar.
3. Abrir uma aplicação, anotar o ID de sessão e PID da aplicação, pressionar **Super+L**. A sessão original deve ficar inativa e uma **nova greeter, executada como lightdm**, deve pedir autenticação. Confirmar que uma palavra-passe incorreta não expõe o desktop. Com a correta, a sessão deve voltar a ativa com o **mesmo** ID e aplicação.
4. Num ambiente de teste com suspensão funcional, confirmar também o comportamento de suspender/retomar; em configurações com vários ecrãs, confirmar ambas as saídas. Marcar só a configuração de seat que passou o teste; não propagar o marcador de QA para a ISO live.

Integração: [LightDM](https://github.com/canonical/lightdm), [light-locker](https://github.com/the-cavalry/light-locker), [pacote Debian](https://packages.debian.org/trixie/lightdm). A greeter e a composição visual são do Vetra.
