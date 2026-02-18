# Pulumi OpenStack Hello World

Deploy a web server and Swift object storage to a local OpenStack instance running entirely in Docker. The VM fetches an `index.html` from Swift at boot and serves it — a self-contained playground for experimenting with Pulumi's OpenStack provider, no remote cloud account required.

## What It Does

The Pulumi program in `__main__.py` creates:

1. **Swift container** (`web-content`) with public read access
2. **HTML object** (`index.html`) uploaded to the container
3. **Security group** (`web-sg`) allowing HTTP and SSH ingress
4. **Neutron port** (`web-server-port`) on the private network
5. **Floating IP** (`web-server-fip`) on the public network, associated with the port
6. **Compute instance** (`web-server`) — a cirros VM that downloads the HTML from Swift at boot and serves it with busybox httpd

The Docker Compose stack provides a full OpenStack backend via DevStack:

| Host Port | Service |
|-----------|---------|
| 80 | Apache (Keystone, Glance, Nova, Neutron, Placement, Horizon) |
| 8080 | Swift (object storage) |
| 8888 | Port forward to VM web server (requires socat setup) |

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) (with Compose v2)
- [Pulumi CLI](https://www.pulumi.com/docs/install/)
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (Python package manager)
- Python 3.13+

## Quickstart

### Option A: Automated Setup

```bash
./setup.sh
```

This builds the DevStack container, waits for all services to come up (20-50 min on first run), installs dependencies, configures the Pulumi stack, and runs a preview. When it completes:

```bash
pulumi up --yes
```

### Option B: Manual Setup

#### 1. Start DevStack

```bash
docker compose up -d --build
```

First run builds the Docker image and runs `stack.sh` inside the container. This takes **20-50 minutes**. Monitor progress:

```bash
docker exec devstack journalctl -u devstack -f
```

Wait until Keystone responds:

```bash
curl -sf http://127.0.0.1/identity/v3
```

#### 2. Install Dependencies

```bash
uv sync
```

#### 3. Initialize the Pulumi Stack

```bash
pulumi stack init dev
```

#### 4. Configure OpenStack Credentials

```bash
pulumi config set openstack:authUrl http://127.0.0.1/identity/v3
pulumi config set openstack:userName admin
pulumi config set openstack:password superuser --secret
pulumi config set openstack:tenantName admin
pulumi config set openstack:region RegionOne
pulumi config set openstack:insecure true
```

#### 5. Deploy

```bash
pulumi up --yes
```

#### 6. Verify

```bash
pulumi stack output
```

Expected output:

```
Current stack outputs (8):
    OUTPUT            VALUE
    container_name    web-content
    floating_ip       <floating-ip>
    instance_id       <uuid>
    instance_ip       <ip>
    instance_name     web-server
    object_name       index.html
    security_group    web-sg
    swift_url         http://127.0.0.1:8080/v1/AUTH_<project_id>/web-content/index.html
```

Check the VM status:

```bash
docker exec devstack openstack server show web-server
```

Browse to **http://localhost** and log in to Horizon:

| Field | Value |
|-------|-------|
| User Name | `admin` |
| Password | `superuser` |

#### 7. View the Swift content in your browser

The HTML uploaded to Swift is directly accessible at:

```
http://localhost:8080/v1/AUTH_<project_id>/web-content/index.html
```

Get the exact URL from `pulumi stack output swift_url`.

#### 8. (Optional) Port forward the VM web server

Once the VM has finished booting, you can forward its HTTP port to the host via socat:

```bash
docker exec devstack apt-get install -y socat
docker exec -d devstack socat TCP-LISTEN:8888,fork,reuseaddr TCP:<floating-ip>:80
```

Replace `<floating-ip>` with the value from `pulumi stack output floating_ip`. Then browse to **http://localhost:8888**.

## Cleanup

```bash
pulumi destroy --yes    # Remove Pulumi-managed resources
docker compose down     # Stop and remove container
```

## Troubleshooting

### DevStack stack.sh fails

Check the DevStack log inside the container:

```bash
docker exec devstack journalctl -u devstack --no-pager
docker exec devstack cat /opt/stack/logs/stack.sh.log
```

### Port 80 already in use

DevStack maps container port 80 (Apache) to host port 80. All OpenStack APIs are served via Apache path-based routing, so the Pulumi provider discovers endpoints from the Keystone service catalog and port 80 must be mapped 1:1. If port 80 is unavailable, you'll need to update all Keystone endpoints inside the container.

### Slow first start

The first `docker compose up` takes 20-50 minutes because DevStack runs `stack.sh` to install and configure all OpenStack services. Subsequent `docker compose stop` / `docker compose start` cycles are much faster since services just restart.

### VM is very slow to boot

On Apple Silicon, the compute instance runs under triple emulation (Apple Silicon → Rosetta x86_64 container → QEMU aarch64 VM). The VM kernel may take 30+ minutes to boot, or may not produce console output at all. This is a limitation of nested emulation — all other OpenStack services (Swift, Keystone, Glance, Nova API, Neutron) work normally.

To verify the VM is running:

```bash
docker exec devstack virsh list
docker exec devstack bash -c 'source /opt/stack/devstack/openrc admin admin && openstack server show web-server'
```

### Container recreated, resources lost

Running `docker compose down` + `docker compose up` destroys and recreates the container, losing all DevStack state. Use `docker compose stop` / `docker compose start` to preserve state between restarts. If the container is recreated, run `pulumi refresh --yes && pulumi up --yes` to redeploy. You will also need to reapply the Nova CPU mode fix:

```bash
docker exec devstack bash -c 'sed -i "s/cpu_mode = host-passthrough/cpu_mode = none/" /etc/nova/nova-cpu.conf /etc/nova/nova.conf && systemctl restart devstack@n-cpu'
```
