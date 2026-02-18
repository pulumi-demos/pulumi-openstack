"""A Pulumi program that deploys a web server to OpenStack with content from Swift."""

import pulumi
import pulumi_openstack as openstack

# ---------------------------------------------------------------------------
# 1. Swift: public container + index.html upload
# ---------------------------------------------------------------------------

container = openstack.objectstorage.Container("web-content",
    name="web-content",
    container_read=".r:*,.rlistings",
    metadata={
        "environment": "dev",
        "managed-by": "pulumi",
    },
)

index_html = openstack.objectstorage.ContainerObject("index-html",
    container_name=container.name,
    name="index.html",
    content_type="text/html",
    content="""\
<!DOCTYPE html>
<html>
<head><title>Hello from OpenStack</title></head>
<body>
<h1>Hello World!</h1>
<p>Served by a cirros VM, content fetched from Swift at boot.</p>
<p>Deployed with <strong>Pulumi</strong>.</p>
</body>
</html>
""",
)

# ---------------------------------------------------------------------------
# 2. Look up DevStack defaults
# ---------------------------------------------------------------------------

cirros = openstack.images.get_image(
    name_regex="cirros",
    most_recent=True,
)

tiny = openstack.compute.get_flavor(name="m1.tiny")

private_net = openstack.networking.get_network(name="private")

admin_project = openstack.identity.get_project(name="admin")

# ---------------------------------------------------------------------------
# 3. Security group: allow HTTP + SSH ingress
# ---------------------------------------------------------------------------

web_sg = openstack.networking.SecGroup("web-sg",
    name="web-sg",
    description="Allow HTTP and SSH ingress",
)

http_rule = openstack.networking.SecGroupRule("http-ingress",
    security_group_id=web_sg.id,
    direction="ingress",
    ethertype="IPv4",
    protocol="tcp",
    port_range_min=80,
    port_range_max=80,
    remote_ip_prefix="0.0.0.0/0",
)

ssh_rule = openstack.networking.SecGroupRule("ssh-ingress",
    security_group_id=web_sg.id,
    direction="ingress",
    ethertype="IPv4",
    protocol="tcp",
    port_range_min=22,
    port_range_max=22,
    remote_ip_prefix="0.0.0.0/0",
)

# ---------------------------------------------------------------------------
# 4. Port + Floating IP for host access
# ---------------------------------------------------------------------------

public_net = openstack.networking.get_network(name="public")

server_port = openstack.networking.Port("web-server-port",
    name="web-server-port",
    network_id=private_net.id,
    security_group_ids=[web_sg.id],
    admin_state_up=True,
)

floating_ip = openstack.networking.FloatingIp("web-server-fip",
    pool=public_net.name,
    port_id=server_port.id,
)

# ---------------------------------------------------------------------------
# 5. Compute instance with user_data that fetches index.html from Swift
# ---------------------------------------------------------------------------

swift_url = f"http://127.0.0.1:8080/v1/AUTH_{admin_project.id}/web-content/index.html"

user_data = f"""\
#!/bin/sh
# Fetch index.html from Swift and serve it
mkdir -p /var/www
wget -O /var/www/index.html "{swift_url}" || echo "<h1>Hello (fallback)</h1>" > /var/www/index.html
# cirros includes busybox httpd
httpd -p 80 -h /var/www
"""

server = openstack.compute.Instance("web-server",
    name="web-server",
    image_id=cirros.id,
    flavor_id=tiny.id,
    security_groups=[web_sg.name],
    user_data=user_data,
    networks=[{
        "port": server_port.id,
    }],
    metadata={
        "environment": "dev",
        "managed-by": "pulumi",
    },
)

# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

pulumi.export("container_name", container.name)
pulumi.export("object_name", index_html.name)
pulumi.export("swift_url", swift_url)
pulumi.export("instance_name", server.name)
pulumi.export("instance_id", server.id)
pulumi.export("instance_ip", server.access_ip_v4)
pulumi.export("floating_ip", floating_ip.address)
pulumi.export("security_group", web_sg.name)
