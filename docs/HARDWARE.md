# Definições de hardware

Abre **Definições** ou usa, por exemplo, `vetra settings net`. Os separadores consultam o sistema quando são abertos. **Atualizar** volta a verificar o estado. Ausência de adaptador, de permissões ou do serviço não ativa nenhum controlo fictício.

| Página | O que faz | Limites |
|---|---|---|
| Ecrã | Lista as saídas X11 ativas e os modos anunciados pelo XRandR. Uma alteração tem confirmação de 15 segundos. | Se a janela fechar, ou se o tempo terminar, um processo independente repõe o modo e a frequência anteriores. Se o adaptador aplicar outro modo enquanto a confirmação está aberta, não o substitui nem anuncia sucesso. A seleção é da sessão. |
| Rede | Mostra estado Ethernet e Wi-Fi; ativa/desativa o rádio Wi-Fi, procura pontos de acesso e liga à rede escolhida. | Aberta, OWE, WPA pessoal e WPA3 pessoal. Redes empresariais, ocultas e WEP não são configuradas neste ecrã. Não é feita uma pesquisa ativa até escolher **Procurar redes**. |
| Bluetooth | Lê adaptadores BlueZ, liga/desliga o rádio, procura equipamentos durante cinco segundos a pedido e liga/desliga um equipamento já emparelhado. | Equipamentos novos são identificados, mas não há emparelhamento nem aceitação automática de PIN. Sem adaptador, os controlos ficam desativados. |
| Som | Lê as saídas PipeWire/PulseAudio; permite escolher a predefinida, ajustar volume e silenciar cada saída. | Uma aplicação que já esteja a tocar pode conservar a saída antiga. |
| Energia | Lê baterias do sistema, brilho físico via brightnessctl e perfis suportados pelo power-profiles-daemon. | Monitores externos/virtuais nem sempre expõem retroiluminação. O brilho de software da barra rápida é um controlo separado. |
| Acessibilidade | Texto maior, menos movimento, superfícies opacas e alto contraste. | O alto contraste restaura o tema anterior quando desativado. As preferências dizem respeito à interface Vetra; não alteram todas as aplicações de terceiros. |

**Escala e vidro.** A opção **Texto maior** ajusta a tipografia Vetra, não o fator de escala de todo o sistema. Quando o Qt já está configurado a 150% ou 200%, o gestor reserva as dimensões físicas das barras ao maximizar, sem mudar a resolução. **Usar superfícies opacas** desliga a composição ao vivo do ambiente; não altera janelas de aplicações alheias. Os dois painéis de preferências refletem a mudança mesmo quando já estão abertos.

**Privacidade do Wi-Fi.** A palavra-passe introduzida segue pela entrada padrão de um auxiliar local (não pela linha de comandos, ambiente, ficheiro de configuração ou histórico). A ligação passa ao NetworkManager via D-Bus, apenas para o ponto de acesso escolhido. O perfil é volátil: não é escrito em disco e é removido ao desligar. O Vetra não lê palavras-passe de outros perfis. As permissões continuam a ser as do equipamento e da sessão. Referência: [API AddAndActivateConnection2 do NetworkManager](https://networkmanager.dev/docs/api/latest/gdbus-org.freedesktop.NetworkManager.html).

**Teste de desenvolvimento:** com PyQt6 disponível, corre `QT_QPA_PLATFORM=offscreen python3 tests/test_hardware_settings.py -v`. Usa dispositivos simulados para provar a lógica; não muda redes, resolução, som ou brilho do computador de desenvolvimento. Na máquina real, testar também com/sem o respetivo adaptador e com uma rede autorizada de teste. Um teste numa máquina virtual não valida o rádio físico de um portátil.

**Wi-Fi na imagem.** A base inclui explicitamente o `wpa_supplicant`, a base de domínios regulatórios e o serviço polkit para o NetworkManager autorizar a sessão local. O build verifica estes componentes sem ativar o rádio ou alterar permissões. Isto não inclui automaticamente o firmware específico de cada placa nem comprova que uma ligação física funciona. Em VirtualBox a interface de rede virtual é normalmente Ethernet, mesmo quando o anfitrião usa Wi-Fi.
