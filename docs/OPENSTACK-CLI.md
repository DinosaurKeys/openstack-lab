# OpenStack command line, one step at a time

[← Full installation guide](FULL-INSTALLATION-GUIDE.md) | [Home](../README.md) | [Terraform and CI/CD →](TERRAFORM-AND-CI.md)

## Purpose and safety

The OpenStack CLI talks to an existing cloud's APIs. This page first **reads** information, then shows optional commands that **create resources**. Use a disposable project with permission and quota, not an important workload. Run on a machine that has `openstack` installed and can securely reach the cloud. Never paste passwords, tokens or private keys into commands, chat or Git.

## 1. Check the client and authentication

Activating a Python virtual environment makes the `openstack` program available; it does **not** by itself select a cloud or load credentials. If you see `Missing value auth-url required for auth plugin password`, authentication settings are missing from the current shell. Use the approved authentication method for your cloud before retrying.

**Option A — an existing Kolla admin openrc:** On the deployment host, first confirm that the file is the trusted, current file for your cloud and uses the intended HTTPS endpoint and CA trust. If `/etc/kolla/admin-openrc.sh` is readable by your user and has been reviewed for this environment, run:

```bash
source /etc/kolla/admin-openrc.sh
```

This loads credentials into the **current shell**; it does not install the CLI or create a cloud resource. The file is a shell script, so source only a trusted file. Do not print, commit or share its contents, shell environment, passwords or tokens. The `kolla-admin` identity is privileged; use project-scoped least-privilege credentials for routine practice when available. Start a fresh shell if old `OS_CLOUD` or `OS_CLIENT_CONFIG_FILE` settings conflict; exit the session when finished to clear its shell credentials.

**Option B — a configured `clouds.yaml`:** Use the protected file and named cloud created for your deployment. For this guide's clean-install workflow, [Step 10.1](FULL-INSTALLATION-GUIDE.md#101--prepare-the-openstack-client) documents how to configure `OS_CLOUD` and a private client file. Do not regenerate client credentials or rerun `post-deploy` just to start a new shell.

```bash
openstack --version
openstack token issue -c expires
openstack catalog list
```

The token command prints the expiry column rather than the token. If authentication fails, check the selected cloud, credentials, API reachability and CA trust. For a Kolla-generated client configuration, see [Step 10.1 of the installation guide](FULL-INSTALLATION-GUIDE.md#101--prepare-the-openstack-client). Do not use `--insecure` as a fix for certificate problems.

## 2. Discover what you can use

Run each command and review its output; names/IDs are chosen from **your** cloud, not copied from this guide.

### List flavors: VM sizes

```bash
openstack flavor list
```

A flavor describes VM resources such as vCPU, RAM and root disk. Choose one supported by your image and available quota.

### List images: operating system templates

```bash
openstack image list
```

Pick an `active` image you trust. Confirm it supports your intended login method and that you know its default username.

### List networks and subnets

```bash
openstack network list
openstack subnet list
```

Select a tenant network with a suitable subnet and DHCP, if required. The network must be reachable through the appropriate router and external network for floating IPs to work.

### List security groups and key pairs

```bash
openstack security group list
openstack keypair list
```

A security group controls traffic; a key pair identifies the public key for SSH. Check that the selected group permits only intended ingress from a trusted source. Key names refer to public keys registered in OpenStack; keep private keys outside Git.

### List servers and floating IPs

```bash
openstack server list
openstack floating ip list
```

These are point-in-time lists for the selected project and permissions. An empty list can simply mean no resources are present.

## 3. Optional: launch a disposable instance

**This creates a VM and consumes quota.** First select existing resources from the previous lists. Set the following values to **your actual names or IDs**; the strings below are placeholders, not real cloud resources:

```bash
FLAVOR='REPLACE_WITH_FLAVOR_NAME_OR_ID'
IMAGE='REPLACE_WITH_IMAGE_NAME_OR_ID'
NETWORK='REPLACE_WITH_NETWORK_NAME_OR_ID'
SECURITY_GROUP='REPLACE_WITH_SECURITY_GROUP_NAME_OR_ID'
KEYPAIR='REPLACE_WITH_KEYPAIR_NAME'
INSTANCE='learning-vm'
```

After replacing every placeholder and reviewing the selected resources:

```bash
openstack server create \
  --flavor "$FLAVOR" \
  --image "$IMAGE" \
  --network "$NETWORK" \
  --security-group "$SECURITY_GROUP" \
  --keypair "$KEYPAIR" \
  --wait "$INSTANCE"
```

`--wait` waits for the build to finish or fail. Then check:

```bash
openstack server show "$INSTANCE"
openstack server list
```

Look for `ACTIVE` and the expected network. `ACTIVE` does **not** prove SSH, guest boot completion or external connectivity. If the build fails, examine server fault details and quota before trying again. Do not create duplicates.

## 4. Optional: allocate and attach a floating IP

**This allocates a public/provider-network address and changes networking.** Confirm the external network, router, quota, security-group rules and reachability first. Set the name or ID of the actual external network:

```bash
EXTERNAL_NETWORK='REPLACE_WITH_EXTERNAL_NETWORK_NAME_OR_ID'
openstack floating ip create "$EXTERNAL_NETWORK"
```

Record the `floating_ip_address` shown by the command. Do not run `create` again if it succeeded. Replace the placeholder below with the address you just allocated:

```bash
FLOATING_IP='REPLACE_WITH_ALLOCATED_FLOATING_IP'
openstack server add floating ip "$INSTANCE" "$FLOATING_IP"
openstack server show "$INSTANCE"
openstack floating ip list
```

A floating IP can be private to a lab network; it is not necessarily Internet-accessible. Confirm routing and ingress rules before testing. An SSH attempt requires the correct image username, corresponding private key and trusted host verification.

## 5. Cleanup deliberately

Deleting a VM can remove data. **Do not run cleanup until you have checked the project, instance ID, attached volumes, floating IP ownership and backups.** Disassociating an IP is different from releasing it; retained floating IPs consume quota. Use the official command help to review the exact operations:

```bash
openstack help server remove floating ip
openstack help floating ip delete
openstack help server delete
```

Record what you created and clean up only those resources under your lab's change procedure. The guide intentionally does not blindly delete resources.

[Next: Terraform and CI/CD →](TERRAFORM-AND-CI.md)
