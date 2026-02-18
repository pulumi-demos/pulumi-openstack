FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
ENV container=docker

# Install prerequisites
RUN apt-get update && apt-get install -y \
    systemd systemd-sysv \
    sudo iproute2 git curl wget \
    bridge-utils iptables \
    python3 python3-pip python3-venv \
    lsb-release net-tools \
    ca-certificates openssh-client \
    kmod procps \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Remove unnecessary systemd units that cause issues in containers
RUN rm -f /lib/systemd/system/multi-user.target.wants/* \
    /etc/systemd/system/*.wants/* \
    /lib/systemd/system/local-fs.target.wants/* \
    /lib/systemd/system/sockets.target.wants/*udev* \
    /lib/systemd/system/sockets.target.wants/*initctl* \
    /lib/systemd/system/basic.target.wants/* \
    /lib/systemd/system/anaconda.target.wants/* \
    /lib/systemd/system/plymouth* \
    /lib/systemd/system/systemd-update-utmp*

# Create the stack user (DevStack requirement)
# chmod 755 ensures Apache (www-data) can traverse into /opt/stack/data/venv
# for mod_wsgi to load the Keystone WSGI app
RUN useradd -s /bin/bash -d /opt/stack -m stack \
    && chmod 755 /opt/stack \
    && echo "stack ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/stack \
    && chmod 0440 /etc/sudoers.d/stack

# Clone DevStack
RUN git clone https://opendev.org/openstack/devstack /opt/stack/devstack \
    && chown -R stack:stack /opt/stack

# Copy DevStack configuration
COPY local.conf /opt/stack/devstack/local.conf
RUN chown stack:stack /opt/stack/devstack/local.conf

# Copy systemd service files
COPY devstack.service /etc/systemd/system/devstack.service
COPY iscsid.service /etc/systemd/system/iscsid.service

# Enable the DevStack service
RUN systemctl enable devstack.service

# Mask services that fail in containers
RUN systemctl mask systemd-remount-fs.service \
    systemd-logind.service \
    getty.target \
    console-getty.service

VOLUME ["/sys/fs/cgroup"]

STOPSIGNAL SIGRTMIN+3

CMD ["/sbin/init"]
