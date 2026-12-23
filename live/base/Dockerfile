# Target-native build tools and all development headers stay out of the Live root.
FROM debian:trixie-slim AS optical-build
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get -o Acquire::Retries=4 update && apt-get -o Acquire::Retries=4 --no-install-recommends -y install \
    build-essential git meson ninja-build pkg-config libepoxy-dev libpixman-1-dev uthash-dev libx11-dev libx11-xcb-dev \
    libxcb1-dev libxcb-composite0-dev libxcb-damage0-dev libxcb-glx0-dev libxcb-present-dev libxcb-randr0-dev \
    libxcb-render0-dev libxcb-shape0-dev libxcb-sync-dev libxcb-xfixes0-dev libxcb-image0-dev libxcb-util-dev \
    libxcb-render-util0-dev libev-dev libconfig-dev libgl-dev libegl-dev libglx-dev && rm -rf /var/lib/apt/lists/*
COPY optics-v6/ /src/optics-v6/
RUN sh /src/optics-v6/build-private.sh /src/optics-v6/picom-12.5.tar.gz /staging
FROM python:3.13-slim-trixie AS slides
RUN pip install --no-cache-dir --no-deps --only-binary=:all: --target=/slides python-pptx==1.0.2
FROM debian:trixie-slim
ENV DEBIAN_FRONTEND=noninteractive
COPY --from=optical-build /staging/usr/local/share/vetra/optics/ /usr/local/share/vetra/optics/
COPY --from=slides /slides/ /usr/local/lib/python3.13/dist-packages/
COPY packages /packages
COPY hardware-firmware.list /hardware-firmware.list
COPY vetra_catalog.py /usr/local/share/vetra/vetra_catalog.py
RUN set -eux; \
    sed -i 's/^Components: main$/Components: main non-free-firmware/' /etc/apt/sources.list.d/debian.sources; \
    grep -qx 'Components: main non-free-firmware' /etc/apt/sources.list.d/debian.sources; \
    apt-get -o Acquire::Retries=4 update; \
    cat /packages /hardware-firmware.list | xargs apt-get -o Acquire::Retries=4 -y --no-install-recommends install; \
    while IFS= read -r pkg; do \
        test "$(dpkg-query -W -f='${Status}' "$pkg")" = 'install ok installed'; \
        test -s "/usr/share/doc/$pkg/copyright"; \
        case "$pkg" in \
            firmware-*) dpkg-query -L "$pkg" | awk '/^\/usr\/lib\/firmware\// {print}' | \
                (while IFS= read -r blob; do if [ -f "$blob" ] && [ -s "$blob" ]; then exit 0; fi; done; exit 1);; \
            alsa-ucm-conf) test -s /usr/share/alsa/ucm2/ucm.conf;; \
        esac; \
    done < /hardware-firmware.list; \
    rm /hardware-firmware.list; \
    /usr/bin/python3 -I /usr/local/share/vetra/vetra_catalog.py /usr/local/share/vetra/debian-apps.json.gz; \
    rm /packages; rm -rf /var/lib/apt/lists/*; \
    python3 -c 'import pptx, openpyxl, docx'; \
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

# Fail early if the runtime-only base lacks a dependency of the private GLX build.
RUN set -eu; test -x /usr/bin/picom; ldd /usr/local/share/vetra/optics/picom > /tmp/optical-libs; \
    if grep -F 'not found' /tmp/optical-libs; then exit 1; fi; rm /tmp/optical-libs
