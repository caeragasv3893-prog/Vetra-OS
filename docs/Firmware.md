# Firmware da imagem Live amd64

O Vetra usa o kernel Debian e os seus módulos. A imagem obtém o firmware do componente **non-free-firmware** dos mesmos repositórios Debian assinados, sem ativar `contrib`, `non-free`, repositórios de fabricantes, controladores gráficos proprietários ou um kernel experimental. A lista explícita encontra-se em [hardware-firmware.list](../live/base/hardware-firmware.list). São ficheiros para os drivers existentes; não significam que um modelo de portátil tenha sido validado.

| Pacote | Função |
|---|---|
| firmware-intel-graphics | Firmware para GPUs Intel integradas suportadas por i915/xe |
| firmware-iwlwifi | Firmware de várias placas Intel Wi-Fi e Bluetooth |
| firmware-amd-graphics | Firmware para GPUs AMD suportadas pelo kernel |
| firmware-realtek e firmware-mediatek | Firmware para vários adaptadores de rede e Bluetooth |
| firmware-sof-signed e alsa-ucm-conf | Firmware de áudio SOF e perfis ALSA específicos do equipamento |

O build verifica a presença dos pacotes, dos ficheiros de utilização e dos respetivos avisos de licença em `/usr/share/doc/<pacote>/copyright`. O firmware mantém-se na forma distribuída pela Debian; as licenças dependem do fabricante e do ficheiro. Uma placa não listada ou mais recente pode exigir outro firmware ou kernel. Não há deteção seguida de instalação automática. A RTX 5060 Ti **não foi validada** e não está incluído o driver proprietário NVIDIA.

**Limites de teste.** Num ensaio isolado Debian trixie, os sete pacotes totalizaram 62 128 312 bytes de download e 125 800 448 bytes (~120 MiB) num SquashFS separado com as opções de compressão da ISO. O aumento total depende também das cópias no initramfs e só deve ser indicado depois do build. O teste mede espaço e confirma ficheiros; não demonstra funcionamento de rádios, áudio, suspensão, GPU ou aceleração no portátil.

Para testar num equipamento físico, apenas sessão Live, sem instalar ou formatar discos: anotar chipset e módulo ativo (`lspci -nnk`), confirmar Wi-Fi real, áudio, microfone, brilho, touchpad e monitor externo. Testar suspensão só com trabalho guardado e numa sessão apropriada; Live não é um teste de desbloqueio autenticado. O instalador mantém as restrições de disco virtual. A VM vê componentes virtuais, não comprova o suporte do hardware do anfitrião.
