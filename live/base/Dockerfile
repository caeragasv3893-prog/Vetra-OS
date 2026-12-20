FROM debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive
COPY packages /packages
RUN set -eux; \
    apt-get -o Acquire::Retries=4 update; \
    xargs apt-get -o Acquire::Retries=4 -y --no-install-recommends install < /packages; \
    rm /packages; rm -rf /var/lib/apt/lists/*; \
    test -x /usr/bin/startx; \
    echo 'pt_PT.UTF-8 UTF-8' > /etc/locale.gen; locale-gen; \
    echo 'LANG=pt_PT.UTF-8' > /etc/default/locale; \
    echo 'XKBLAYOUT="pt"' > /etc/default/keyboard; \
    ln -sf /usr/share/zoneinfo/Europe/Lisbon /etc/localtime; \
    useradd --create-home --shell /bin/bash --comment Vetra --groups audio,video,plugdev,netdev,sudo vetra; \
    mkdir -p /etc/sudoers.d; \
    printf 'vetra ALL=(ALL) NOPASSWD: ALL\n' > /etc/sudoers.d/90-vetra-live; \
    chmod 0440 /etc/sudoers.d/90-vetra-live; \
    systemctl enable NetworkManager getty@tty1.service; systemctl set-default multi-user.target; \
    rm -f /usr/sbin/policy-rc.d /var/lib/dbus/machine-id /var/lib/systemd/random-seed; \
    : > /etc/machine-id; ln -s /etc/machine-id /var/lib/dbus/machine-id; \
    update-initramfs -u -k all; \
    ls -lh /boot; lsinitramfs /boot/initrd.img-* | grep 'scripts/live$'
