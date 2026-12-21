# Instalar numa máquina virtual

O ambiente Live continua a arrancar sem instalação. Para guardar o **sistema inteiro**, usa o instalador da ISO e um disco de instalação novo. Não serve para instalar num computador físico nem apagar um disco existente.

1. Desliga a VM (não guardes o estado). No VirtualBox, cria um **clone** de `Vetra-Instalar.vdi` no gestor de discos virtuais, para lhe atribuir um UUID próprio. Liga esse clone como **disco rígido SATA não amovível, sem hot-plug**. No QEMU usa um disco separado em VirtIO. A capacidade inicial é 16 GiB; o ficheiro VDI é esparso e cresce com o uso.
2. Mantém a ISO ligada e arranca pela unidade óptica. Não confundas `Vetra-Instalar.vdi` com `Vetra-Data.vdi`: o segundo guarda a pasta pessoal da sessão Live e **não é um destino de instalação**.
3. No Acesso, pesquisa **Instalar o Vetra OS** (ou executa `vetra install`). Escolhe um disco da lista. Cria o utilizador e a palavra-passe. Na revisão, confere o dispositivo, a capacidade e o plano. Marca a caixa e escreve a frase exata mostrada para desbloquear **Instalar**.
4. A instalação é offline. Depois da cópia da ISO, o destino é um sistema Debian em ext4 normal, não um overlay Live. A tabela GPT tem uma partição de arranque BIOS, uma ESP de 512 MiB e a partição raiz. O GRUB é instalado para BIOS e para o caminho EFI removível (sem alterar NVRAM). Secure Boot não é suportado.
5. Quando aparecer **Concluído**, desliga a VM, retira a ISO e escolhe **Disco rígido** em Sistema → Ordem de arranque. Inicia sessão na conta que criaste. As preferências e ficheiros da sessão Live não são migrados automaticamente.

O instalador só escreve depois de voltar a confirmar a identidade de um disco virtual marcado pelo gerador, sem partições, montagens, assinaturas, dependências ou dados restantes. Não há exceção para discos USB, NVMe, discos de sistema ou partições. Se a energia falhar após a formatação, preserva a imagem se precisares dela e recomeça com outro clone novo; não tentes forçar a deteção.

## Validação

`python3 live/tests/test_installer.py` verifica as regras de seleção e de confirmação, sem privilégios. `QT_QPA_PLATFORM=offscreen python3 live/tests/test_installer.py --wizard` percorre as cinco páginas Qt com um disco simulado (requer PyQt6 e as dependências do desktop). O teste de firmware separado `bash live/test-installer-vm.sh` usa apenas uma cópia temporária do VDI e exige arranque por esse disco sem ISO nem kernel fornecido pelo anfitrião, em BIOS e em UEFI. O código de teste que inicia automaticamente a instalação **só é injetado no initrd descartável**; não é incluído na ISO distribuída.
