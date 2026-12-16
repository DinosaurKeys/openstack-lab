# OpenStack Lab — Full Installation Guide

This is the canonical, from-scratch installation procedure for the lab. It is not a pre-check or a “resume where the existing machines happen to be” guide. Assume the management VM and all three nodes are newly installed; install SSH and Ansible even if the tools are already present on another machine.

> **Scope and verification:** This is a proposed clean-install design for three physical nodes. It is distinct from the existing VM-based lab on standalone Proxmox hosts. The exact public guide has not been verified end to end as a fresh build. Adapt and verify each step for your environment; passing repository CI does not establish a successful deployment or HA.

Follow the numbered steps in order. The deployment method is Kolla-Ansible, installed in a Python virtual environment on a separate management VM. The baseline is Ubuntu Server 24.04 LTS and Kolla-Ansible `stable/2026.2`; the stable branch can move, so record the actual installed version or commit. Do not mix commands, container images, or constraints from another OpenStack series.

[![OpenStack lab architecture and 13-step installation map](../diagrams/openstack-full-installation.svg)](../diagrams/openstack-full-installation.svg)

_At-a-glance map only. The numbered instructions below are the authoritative steps and commands; optional Steps 11–13 follow a tested core cloud._

Official references used by this procedure:

- [Kolla-Ansible 2026.2 Quickstart](https://docs.openstack.org/kolla-ansible/2026.2/user/quickstart.html)
- [Kolla-Ansible 2026.2 Multinode Deployment](https://docs.openstack.org/kolla-ansible/2026.2/user/multinode.html)
- [Kolla-Ansible 2026.2 Support Matrix](https://docs.openstack.org/kolla-ansible/2026.2/user/support-matrix)
- [Kolla-Ansible 2026.2 Series Release Notes](https://docs.openstack.org/releasenotes/kolla-ansible/2026.2.html)
- [Kolla-Ansible Production Architecture Guide](https://docs.openstack.org/kolla-ansible/2026.2/admin/production-architecture-guide.html)
- [Kolla-Ansible Cinder Guide](https://docs.openstack.org/kolla-ansible/2026.2/reference/storage/cinder-guide.html)
- [Kolla-Ansible 2026.2 Grafana Guide](https://docs.openstack.org/kolla-ansible/2026.2/reference/logging-and-monitoring/grafana-guide.html)
- [Netplan MAC matching and interface naming](https://netplan.readthedocs.io/en/stable/matching-interface-by-mac-address/)
- [Netplan YAML reference](https://netplan.readthedocs.io/en/stable/netplan-yaml/)
- [Netplan command reference](https://netplan.readthedocs.io/en/stable/cli/)
- [Ubuntu Server installation tutorial](https://ubuntu.com/tutorials/install-ubuntu-server)

## Target installation

| Host | Planned management address | Kolla-Ansible groups |
|:--|:--|:--|
| Management VM | A unique address, not shared with a node | Deployment host only |
| Node 1 | `NODE1_MGMT_IP` | `control`, `network`, `compute` |
| Node 2 | `NODE2_MGMT_IP` | `control`, `network`, `compute` |
| Node 3 | `NODE3_MGMT_IP` | `control`, `network`, `compute` |

The table lists the required core-role placement. The upstream multinode inventory also has `monitoring` and `storage` groups; Step 5 removes its example hostnames, and the optional Grafana and Cinder steps add real hosts only when those services are selected.

All three physical nodes are intended to carry control, network, and compute services. An odd three-node control group supports quorum for clustered control-plane services, but it does not make every service or storage backend highly available. This is a small learning cluster, not a production design.

Kolla-Ansible’s published minimum host requirements are two network interfaces, 8 GB RAM, and 40 GB disk space. Confirm that every node meets these minimums and has sufficient additional capacity for images, logs, and the small test workloads. Combined control, network, and compute roles are resource-intensive; start with one small test instance and avoid enabling optional services until the core cloud is stable.

## Before starting

- Back up anything on the selected OS disks. Installing Ubuntu with “use entire disk” erases that selected disk.
- Confirm console or other recovery access to all nodes before changing network settings.
- Reserve the three node addresses outside the DHCP pool. Choose a free internal VIP on the management subnet before deployment.
- Use the same hostnames and administrator account on every node. This guide uses `manager`, `node1`, `node2`, and `node3`, and the placeholder `ADMIN_USER`.
- The management VM must have its own unique address and must be able to reach all three nodes.
- Keep generated Kolla passwords, `clouds.yaml`, SSH private keys, and other secrets out of Git and chat.
- Commands that change configuration are written for the clean-install target. Do not run them against an existing, data-bearing cloud without first adapting the plan and obtaining approval.

## Step 1 — Install Ubuntu Server

Install Ubuntu Server 24.04 LTS (amd64) on the management VM and on each physical node. Follow the [Ubuntu Server installation tutorial](https://ubuntu.com/tutorials/install-ubuntu-server).

During installation:

1. Assign the hostnames `manager` (management VM), `node1`, `node2`, and `node3`.
2. Create the same normal administrator account on each machine; do not enable root SSH login.
3. Use the intended OS disk only. Do not select or erase a disk intended for later Cinder storage.
4. Give each machine a unique management address. For the physical nodes, use the planned addresses in the table only after reserving them in the router/DHCP server or confirming the static-address plan.
5. Keep the management VM on the same reachable management network as the nodes.
6. Install only the base OS. Do not manually install OpenStack services, OVS, Docker, or KVM deployment containers; Kolla-Ansible handles the OpenStack host dependencies later.

After the first boot, sign in locally or through the hypervisor console as the administrator account and install operating-system updates:

```bash
sudo apt update
sudo apt full-upgrade -y
sudo reboot
```

Repeat on all four machines. Reconnect after each reboot.

Completion: all four systems boot into Ubuntu Server 24.04, have unique hostnames and addresses, and the three node addresses are reserved.

## Step 2 — Install SSH and create key-based access

Install the SSH packages explicitly on the fresh systems. On the management VM:

```bash
sudo apt update
sudo apt install -y openssh-client openssh-server git python3 python3-venv
sudo systemctl enable --now ssh
```

On each node:

```bash
sudo apt update
sudo apt install -y openssh-server python3 sudo
sudo systemctl enable --now ssh
```

On the management VM, create a dedicated Ed25519 key:

```bash
ssh-keygen -t ed25519 -a 64 -f ~/.ssh/openstack_lab_ed25519
```

Install the public key for the administrator account on each node. Prefer adding the public key through the Ubuntu installer or local console. If using `ssh-copy-id`, run it directly in the management VM terminal; it may ask for the initial account password. Do not put that password in a script, inventory, repository, or chat:

```bash
ADMIN_USER="REPLACE_WITH_ADMIN_USER"
NODE1_MGMT_IP="REPLACE_WITH_NODE1_ADDRESS"
NODE2_MGMT_IP="REPLACE_WITH_NODE2_ADDRESS"
NODE3_MGMT_IP="REPLACE_WITH_NODE3_ADDRESS"
ssh-copy-id -i ~/.ssh/openstack_lab_ed25519.pub "${ADMIN_USER}@${NODE1_MGMT_IP}"
ssh-copy-id -i ~/.ssh/openstack_lab_ed25519.pub "${ADMIN_USER}@${NODE2_MGMT_IP}"
ssh-copy-id -i ~/.ssh/openstack_lab_ed25519.pub "${ADMIN_USER}@${NODE3_MGMT_IP}"
```

Replace the values at the top with the account and addresses chosen in Step 1. If the key has a passphrase, load it into a local SSH agent before running Ansible:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/openstack_lab_ed25519
```

Accept an SSH host key only after confirming the address belongs to the intended node. Do not disable host-key checking.

Completion: SSH to each node with the dedicated key returns its expected hostname without asking for the node account password.

## Step 3 — Install Ansible and Kolla-Ansible on the management VM

Use a dedicated Python virtual environment. Kolla-Ansible 2026.2 supports Ansible 13 or 14; install that supported range explicitly in the virtual environment before installing Kolla-Ansible. Do not mix this deployment environment with Ubuntu’s system Ansible packages.

```bash
sudo apt install -y git curl python3-dev libffi-dev gcc libssl-dev libdbus-glib-1-dev python3-venv
mkdir -p "$HOME/.venvs"
python3 -m venv "$HOME/.venvs/kolla-2026.2"
source "$HOME/.venvs/kolla-2026.2/bin/activate"
python -m pip install --upgrade pip
python -m pip install 'ansible>=13,<15'
python -m pip install 'git+https://opendev.org/openstack/kolla-ansible@stable/2026.2'
```

Create the Kolla configuration directory and copy the matching release’s examples:

```bash
sudo mkdir -p /etc/kolla
sudo chown "$USER":"$USER" /etc/kolla
cp -r "$VIRTUAL_ENV/share/kolla-ansible/etc_examples/kolla/"* /etc/kolla/
cp "$VIRTUAL_ENV/share/kolla-ansible/ansible/inventory/multinode" /etc/kolla/multinode
chmod 700 /etc/kolla
chmod 600 /etc/kolla/passwords.yml
kolla-ansible install-deps
```

Confirm the installed tools come from the virtual environment:

```bash
command -v ansible
ansible --version
kolla-ansible --version
```

Keep the virtual environment active for the remaining Kolla-Ansible commands. The `/etc/kolla/multinode` inventory is copied from the exact installed Kolla release; preserve its other groups and child-group mappings.

Completion: `ansible` and `kolla-ansible` run from the virtual environment, and `/etc/kolla/globals.yml`, `/etc/kolla/passwords.yml`, and `/etc/kolla/multinode` exist.

### Where Ansible is used after Step 3

- Step 4: Ansible can collect network facts, but the management-network cutover is performed one node at a time from a recovery console; losing SSH mid-change can strand a node.
- Step 5: Ansible parses and tests the Kolla inventory after you configure it.
- Step 6: A project playbook audits all four hosts and can optionally correct time settings with authorized privilege escalation.
- Steps 8–9: Kolla-Ansible invokes its own Ansible playbooks to bootstrap, check, and deploy the nodes. Step 7 edits the management host's Kolla configuration first.
- Steps 10–13: Use the OpenStack CLI, Kolla-Ansible, or Terraform as directed. Keep storage initialization and other destructive operations manual until devices and a recovery plan are approved.

## Step 4 — Plan and configure the node networks

Kolla needs a management interface and a separate Neutron external interface. For this two-interface baseline:

- The management NIC carries SSH, Ansible, API/database traffic, and the default Neutron tunnel traffic.
- The second NIC connects to the shared lab switch and is reserved for Neutron provider networking. It must be active at Layer 2 with no configured provider-subnet address or default route; an automatic IPv6 link-local address may still appear. Kolla/Neutron will attach it to the external bridge.
- The provider NIC's link alone does not provide Internet access. Before Step 10, trace each provider cable to its switch and VLAN. Record whether that network has an upstream router, its subnet and gateway, and whether the upstream firewall permits the traffic you need. If it is isolated, floating IPs can work only between systems that can reach that isolated network; Internet access needs an upstream connection.
- If you require a separate tunnel/underlay network as well as management and provider networks, add a third interface per node before proceeding.

For the optional floating-IP exercise in Step 10, agree on a dedicated allocation range with the network administrator. Reserve it outside DHCP and all other static allocations, including the gateway, management addresses and VIP. Record the actual source address or subnet from which you will test SSH; a management VM behind NAT may appear under a different source address. Do not infer a safe range from a failed ping.

### Plan the node SSDs

The intended lab layout is an NVMe OS disk and a separate SATA SSD on each node for possible Cinder LVM storage. This is a storage plan, not permission to initialize disks. On each node, inspect `lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL`, then follow Step 11 to inspect existing LVM metadata and verify stable device identities. Device names can change, and an SSD with existing data or an LVM signature must not be treated as empty. Keep a verified backup that covers any data at risk before approving disk changes.

Keep VM security groups in Step 10: they are OpenStack port firewall rules, not host firewall or Netplan settings.

### Configure the node interfaces

Identify each interface by MAC address and cable path from the physical console. Use these read-only commands on each node, and label the cables before changing configuration:

```bash
ip -brief link
ip -brief address
ip route
for p in /sys/class/net/*/address; do printf '%s ' "${p%/address}"; cat "$p"; done
```

On every host, use consistent names `mgmt0` and `provider0`; Kolla globals use those names on all three nodes. If the interface names differ across hosts, rename each adapter with a Netplan `match.macaddress` rule. Do not copy a MAC address from another node.

On each node, prepare the following YAML as an inactive draft first; the procedure below shows how to review and install it. Replace every `REPLACE_...` value with data inspected on that same node, including that node's management address. Preserve the correct existing gateway, DNS, and any required LAN routes; do not assume the example gateway is correct:

```yaml
network:
  version: 2
  ethernets:
    mgmt0:
      match:
        macaddress: "REPLACE_WITH_THIS_NODE_MANAGEMENT_MAC"
      set-name: mgmt0
      dhcp4: false
      dhcp6: false
      addresses: ["REPLACE_WITH_NODE1_MGMT_IP_CIDR"] # use node2/node3 address on those hosts
      routes:
        - to: default
          via: "REPLACE_WITH_MANAGEMENT_GATEWAY"
      nameservers:
        addresses: ["REPLACE_WITH_DNS_SERVER"]
    provider0:
      match:
        macaddress: "REPLACE_WITH_THIS_NODE_PROVIDER_NIC_MAC"
      set-name: provider0
      dhcp4: false
      dhcp6: false
      optional: true
```

### Back up the current configuration

Sequence to remember: inspect → back up → draft and review → install the new file → park the old file → generate → try → verify before moving to the next node.

Work on one node at a time. These commands assume that `/etc/netplan/50-cloud-init.yaml` is the existing file for this node; confirm the filename first and use the actual existing path consistently if it differs. Also check that no other active `/etc/netplan/*.yaml` file defines the same interfaces. On that node, create and verify a backup before changing any Netplan files. If this backup path already exists, stop and inspect it before rerunning the copy; `cp -a` can replace an existing destination.

```bash
backup="/root/50-cloud-init.yaml.pre-openstack.$(hostname)"
sudo cp -a /etc/netplan/50-cloud-init.yaml "$backup"
sudo cmp -s /etc/netplan/50-cloud-init.yaml "$backup" && echo "Backup verified: $backup"
```

`$(hostname)` runs the `hostname` command and inserts its output into the path. The first line stores that path in the `backup` shell variable; `"$backup"` uses the stored path in the following commands. The comparison prints the confirmation only when the backup matches the original. If it does not print `Backup verified`, stop.

### Create and review an inactive draft

Create the draft in the current user's home directory, not in `/etc/netplan`. Netplan will not use this `.draft` file, so you can review it before it affects networking. The `~` means the current user's home directory.

```bash
nano ~/90-openstack-lab.yaml.draft
```

Paste the YAML template above, save it in nano with Ctrl+O, Enter, and Ctrl+X, then display the saved file and check the MAC addresses, management address, gateway, DNS, and indentation:

```bash
cat ~/90-openstack-lab.yaml.draft
```

Do not proceed until the values match this node's inspected network data.

### Stage the replacement and validate it

After reviewing the draft, run these commands on that same node:

```bash
sudo install -o root -g root -m 600 ~/90-openstack-lab.yaml.draft /etc/netplan/90-openstack-lab.yaml
sudo mv /etc/netplan/50-cloud-init.yaml /etc/netplan/50-cloud-init.yaml.disabled
sudo netplan generate
```

`install` copies the draft and sets its owner, group, and permissions; it does not install a package. `mv` renames the old file rather than deleting it; the `.disabled` suffix keeps it out of Netplan's active `.yaml` files. `netplan generate` validates the YAML and builds backend configuration, but does not apply the network change. If any command reports an error, stop. Do not reboot while the new file is staged but not tested.

If `netplan generate` fails, restore the file set before retrying:

```bash
sudo mv /etc/netplan/90-openstack-lab.yaml /etc/netplan/90-openstack-lab.yaml.failed
sudo mv /etc/netplan/50-cloud-init.yaml.disabled /etc/netplan/50-cloud-init.yaml
sudo netplan generate
```

Correct the draft, review it again, and repeat the staging steps only after the old file is restored. Keep the verified backup.

### Test the cutover from a recovery console

Before applying the new network, confirm physical or virtual console access to this exact node; SSH alone is not an adequate recovery path. Run `netplan try` from that console and keep its countdown prompt open:

```bash
sudo netplan try
```

While the prompt waits, use a second terminal on the node (or another SSH session from the management VM) to check:

```bash
ip -brief link
ip -brief address
ip route
resolvectl dns
ping -c 3 REPLACE_WITH_MANAGEMENT_GATEWAY
```

Replace `REPLACE_WITH_MANAGEMENT_GATEWAY` with this node's actual numeric gateway address before running the ping. Accept the temporary configuration only when `mgmt0` has the planned management address, the default route uses `mgmt0` and the planned gateway, the gateway responds, and `provider0` is up with physical link detected (`LOWER_UP`). `provider0` must not have a configured IPv4 address; an automatic `fe80::` IPv6 link-local address alone is expected. Return to the `netplan try` prompt and press Enter to keep the settings only after these checks pass. Otherwise, do not accept; let the timer expire and keep the console open.

After a successful cutover, verify SSH connectivity from the management VM using this node's new address and the Step 2 key before changing the next node. The Kolla inventory does not exist in configured form until Step 5; after Step 5, verify Ansible connectivity as well. If a try fails or times out, verify the runtime network actually reverted; do not assume the on-disk filenames were restored. Inspect the files and use the restore commands above to return to the original `.yaml` file set before rebooting or retrying. Repeat this procedure for each node, using its own MAC addresses and management address.

### Later management-address changes

The copy-and-rename steps above are a one-time migration per node. For a later address change, edit that node's active `/etc/netplan/90-openstack-lab.yaml`, make a fresh backup as appropriate, run `sudo netplan generate`, then use `sudo netplan try` from a recovery console and repeat the checks. Do not repeat the migration of `50-cloud-init.yaml` unless deliberately changing the Netplan file layout again. After Kolla-Ansible is deployed, also update inventory, host mappings, and service configuration that reference the old address.

After all three nodes pass the network checks, add the host entries to `/etc/hosts` on all four machines, using the actual management VM address:

```text
NODE1_MGMT_IP node1
NODE2_MGMT_IP node2
NODE3_MGMT_IP node3
MANAGEMENT_VM_IP manager
```

Replace every `*_MGMT_IP` and `MANAGEMENT_VM_IP` token with the actual address chosen for that host. Back up and inspect each host's `/etc/hosts` first. Replace an existing `127.0.1.1 node1` (or corresponding node name) mapping rather than adding a conflicting duplicate; preserve localhost and IPv6 entries. Confirm that `node1`, `node2`, `node3`, and `manager` resolve consistently on every machine.

Completion: each node has stable management reachability, the USB/provider interface is connected to the intended switch without a configured provider-subnet address or default route, both interface names are consistent, and hostnames resolve consistently. An automatic IPv6 link-local address on the provider interface is expected.

## Step 5 — Configure the Kolla multinode inventory

Edit `/etc/kolla/multinode`, starting from the copied upstream inventory. Put all three nodes in each of the `control`, `network`, and `compute` groups. Keep the upstream child-group mappings, especially the load balancer mapping to the network group.

Before changing the inventory, make and verify a backup on the management VM:

```bash
cp -a /etc/kolla/multinode /etc/kolla/multinode.pre-step5
cmp -s /etc/kolla/multinode /etc/kolla/multinode.pre-step5 && echo "Inventory backup verified"
```

The first command preserves a copy; the second prints confirmation only when the two files match. Use `sudo` only if the current user does not own `/etc/kolla`.

The upstream file contains active example hosts such as `control01`, `network01`, `compute01`, `monitoring01`, and `storage01`. Replace every active example hostname with a real host from this lab or remove that entry if the optional role is not enabled; never leave these sample names for Ansible to target. Keep the upstream group sections and child-group mappings. For the base deployment, use the three physical nodes in the core groups and leave `monitoring` and `storage` host entries empty until Step 13 for monitoring and Step 11 for storage, respectively.

Edit the corresponding sections in the copied inventory as follows:

```ini
[control]
node1 ansible_host=NODE1_MGMT_IP
node2 ansible_host=NODE2_MGMT_IP
node3 ansible_host=NODE3_MGMT_IP

[network]
node1
node2
node3

[compute]
node1
node2
node3

[monitoring]
# Add real host aliases here in Step 13 if enabling monitoring.

[storage]
# Add real host aliases here in Step 11 if enabling Cinder storage.

[all:vars]
ansible_ssh_user=REPLACE_WITH_ADMIN_USER
ansible_become=True
ansible_private_key_file=REPLACE_WITH_HOME_PATH/.ssh/openstack_lab_ed25519
```

Replace all `NODE*_MGMT_IP`, `REPLACE_WITH_ADMIN_USER`, and `REPLACE_WITH_HOME_PATH` values with the clean-install addresses and account path. If the upstream sample already contains these group headers, edit those sections rather than adding duplicate groups. Remove its example host entries from optional groups before the base deployment; add only real host aliases later if enabling those services. Do not store a sudo password in the inventory. Use a locally approved secure privilege-escalation method; Kolla requires the deployment account to become root on target nodes.

Do not enable a Cinder backend or create storage volumes in this step. Storage is handled separately in Step 11; monitoring is handled separately in Step 13.

Check that Ansible sees exactly three nodes in all three roles and that SSH works:

```bash
ansible-inventory -i /etc/kolla/multinode --graph
ansible -i /etc/kolla/multinode control -m ping -e '{"ansible_become": false}'
```

The `control` group is the three physical nodes, so the local deployment host is not included in this SSH test. The temporary `ansible_become` override is only for the non-privileged ping check; Kolla deployment tasks still need the approved privilege-escalation method.

Ansible may warn about hyphens in the upstream group names. Preserve those release-provided names and mappings; do not rename groups to silence the warning.

Completion: each node appears in `control`, `network`, and `compute`; no upstream sample hostname remains active; the other Kolla groups and child-group mappings remain intact; Ansible returns `pong` from all three real nodes.

## Step 6 — Verify hostnames and time synchronization

Kolla-Ansible 2026.2 accepts any one active host time service from this list: `chrony`, `chronyd`, `ntp`, `ntpd`, or `systemd-timesyncd`. These are alternatives; you do not need to install all of them. On Ubuntu 24.04 LTS, `systemd-timesyncd` is normally enabled by default. Ubuntu changed the default to Chrony starting with 25.10. See [Ubuntu's time synchronization guide](https://ubuntu.com/server/docs/use-timedatectl-and-timesyncd/).

On the management VM, use the checkout at `$HOME/fishbone` and activate the Kolla virtual environment. `fishbone` is an example directory name, not a hostname. If that path is absent, the public repository can be cloned over HTTPS without configuring a GitHub SSH key:

```bash
git clone https://github.com/DinosaurKeys/openstack-lab.git "$HOME/fishbone"
```

The project playbook checks hostname resolution, timezone, clock synchronization, and active time services on the `control` nodes and the upstream inventory's `deployment` group (localhost). Audit mode is read-only:

```bash
cd "$HOME/fishbone" && source "$HOME/.venvs/kolla-2026.2/bin/activate"
```

Stop if that command fails. Then run:

```bash
ansible-playbook -i /etc/kolla/multinode \
  "$HOME/fishbone/ansible/playbooks/ensure-time-sync.yml" \
  -e '{"ansible_become": false}'
```

The long service list is one probe for several possible service names; the playbook reports each status. Missing or inactive alternatives are normal. At least one must be `active`, the timezone must match `time_sync_timezone` exactly, and `NTPSynchronized` must be `yes`. The expected timezone defaults to `Europe/Bucharest`, the chosen setting for all four systems in this lab. The playbook validates that the expected zone is available on each host before any changes. If all assertions pass on all four systems, Step 6 is complete. Do not install Chrony if `systemd-timesyncd` is already active and synchronized.

If the audit finds a timezone mismatch or no supported time service active, the playbook can correct it. It sets the expected timezone when needed; it installs, enables, and starts Chrony only when none of the supported services is active. If a service is active but the clock is not synchronizing, it waits and reports failure rather than installing a second daemon. Review the audit result, then explicitly enable changes:

```bash
ansible-playbook -i /etc/kolla/multinode \
  "$HOME/fishbone/ansible/playbooks/ensure-time-sync.yml" \
  -e '{"time_sync_apply": true, "ansible_become": true}' \
  --become
```

The example assumes verified passwordless sudo on every target. If a password is required, add `--ask-become-pass` (`-K`) to prompt locally; never put the password in the inventory. One password is used for the selected hosts. If host passwords differ, run the apply command with `--limit node1`, then `node2`, `node3`, and `localhost` (the management VM) separately. Installing Chrony may replace a conflicting time-service package: review your distribution's package changes before applying. The install path requires working APT repositories and reachable time servers.

To choose UTC instead, explicitly set the same override on both audit and any later apply command. This example audits only; adding `"time_sync_apply": true` and become options would authorize changes:

```bash
ansible-playbook -i /etc/kolla/multinode \
  "$HOME/fishbone/ansible/playbooks/ensure-time-sync.yml" \
  -e '{"time_sync_timezone": "Etc/UTC", "ansible_become": false}'
```

The playbook is intentionally read-only by default. Its source is [`ansible/playbooks/ensure-time-sync.yml`](../ansible/playbooks/ensure-time-sync.yml). Completion means all four systems resolve each node name to its inventory address, use the expected timezone, have one supported time service active, and report a synchronized clock.

## Step 7 — Configure Kolla globals and generated passwords

**Where:** Do this entire step on the management VM, not on each node. `/etc/kolla/globals.yml` tells Kolla-Ansible how to configure the nodes later; `/etc/kolla/passwords.yml` holds the generated service secrets. This step does not deploy OpenStack.

### 7.1 — Confirm the network details

Before editing, confirm that Step 4 established the same interface names on all three nodes. In the examples below, `mgmt0` is the management interface, and `provider0` is the separate provider-network interface. If you selected different names, use your verified names instead.

Choose a virtual IP (VIP) on the management subnet. This is a shared address used to reach OpenStack endpoints; it is **not** the address of a node or the management VM. Reserve it in the network's address plan, outside the DHCP allocation pool or through an appropriate reservation, and verify it is not assigned to another device. An unanswered ping alone does not prove an address is unused. Do not continue until the VIP and interface names are confirmed.

### 7.2 — Back up and edit the settings

On the management VM, with the Kolla virtual environment active, first create a backup. If the backup already exists, stop and inspect it rather than overwriting it:

```bash
if [ -e /etc/kolla/globals.yml.pre-step7 ]; then
  printf '%s\n' 'Backup already exists; inspect it before continuing.'
else
  cp -a /etc/kolla/globals.yml /etc/kolla/globals.yml.pre-step7 && \
    cmp -s /etc/kolla/globals.yml /etc/kolla/globals.yml.pre-step7 && \
    printf '%s\n' 'Backup verified.'
fi
```

Continue only if the backup is verified. Open the file on the management VM:

```bash
nano /etc/kolla/globals.yml
```

In nano, use Ctrl+W to find each setting below. Edit an existing setting or uncomment its line by removing the leading `#`; if it is absent, add it. Keep only **one active line per setting**. Replace the VIP placeholder with the address you reserved; leave the other lines in the file intact.

```yaml
kolla_base_distro: "ubuntu"
network_interface: "mgmt0"
neutron_external_interface: "provider0"
enable_neutron_provider_networks: true
kolla_internal_vip_address: "REPLACE_WITH_RESERVED_MANAGEMENT_VIP"
```

- `kolla_base_distro` selects Ubuntu-based Kolla images.
- `network_interface` selects the nodes' management interface.
- `neutron_external_interface` selects their separate provider interface; it must not have a configured provider-subnet address or default route.
- `enable_neutron_provider_networks` enables Neutron provider networks.
- `kolla_internal_vip_address` is the reserved shared management-network VIP.

**API transport security:** These five settings do not enable TLS. Kolla's default is TLS disabled, so credentials and API traffic can be exposed on the network. Do not use this baseline beyond a trusted, isolated test network. Before deployment for any broader use, design and configure HTTPS and client CA trust using the [2026.2 Kolla TLS guide](https://docs.openstack.org/kolla-ansible/2026.2/admin/tls.html), including a certificate matching the actual VIP/DNS name. VIP TLS protects client-to-HAProxy traffic; backend TLS is a separate configuration. The separate VM lab's HTTPS record does not verify this clean-install path.

**HA boundary:** These settings do not enable Neutron L3/DHCP agent HA. Review the [release-specific Neutron HA documentation](https://docs.openstack.org/kolla-ansible/2026.2/reference/networking/neutron.html#l3-agent-high-availability), select the right backend and configuration, and test failover before claiming network HA.

Save with Ctrl+O, press Enter, then exit with Ctrl+X. Reopen the file if needed and check the five settings, spelling, indentation and the VIP. Confirm the `network` inventory group includes all three nodes. Do not paste passwords or other secrets into chat or Git.

### 7.3 — Generate service passwords

On the management VM, still in the Kolla virtual environment, generate any missing Kolla service passwords and restrict the file permissions:

```bash
kolla-genpwd
chmod 600 /etc/kolla/passwords.yml
```

Keep `/etc/kolla/passwords.yml` private and back it up securely; do not print it, copy it into Git, or share its contents. Preserve existing deployment passwords on reruns; don't replace or regenerate them blindly for an existing cloud.

**Step 7 is complete when:** the five settings use the verified interface names and reserved VIP, the globals backup is verified, and service passwords are generated and protected on the management VM. No node configuration is applied until a later Kolla-Ansible command.

## Step 8 — Bootstrap node dependencies and run Kolla prechecks

**Run this step on the management VM, not separately on the nodes.** Kolla-Ansible is an Ansible-based deployment tool: it reads `/etc/kolla/multinode` to learn where the hosts are, then runs its own Ansible playbooks over SSH. `bootstrap-servers` installs and configures host dependencies; `prechecks` tests whether the hosts are ready. Bootstrap changes the hosts, so review the [host configuration reference](https://docs.openstack.org/kolla-ansible/2026.2/reference/deployment-and-bootstrapping/bootstrap-servers.html) and maintain console access before proceeding.

### 8.1 — Understand SSH and sudo

SSH authenticates your normal administrator account to a node. Installing packages and configuring system services also requires root privileges. Ansible calls the switch to root **become** (usually implemented with `sudo`). A successful SSH or `ping` test does not prove become works.

For the password-prompt method, the same become password must work on all selected hosts, including `localhost` if the inventory targets it. Enter it only at Ansible's terminal prompt; never put it in a command, environment variable, inventory, repository, or chat. Anyone with become privileges can make root-level changes, so secure the administrator and SSH accounts.

On the management VM, first test the existing passwordless sudo configuration on all intended nodes and the deployment host, without prompting:

```bash
ANSIBLE_BECOME_ASK_PASS=false ansible -i /etc/kolla/multinode 'control:deployment' \
  -m ansible.builtin.command -a 'id -u' \
  -e '{"ansible_become": true, "ansible_become_flags": "-H -n"}'
```

Each of the three nodes and `localhost` must return `0` and `rc=0`. `id -u` only reports the effective user ID; the command module may label it `CHANGED` even though this probe makes no configuration changes. If any host fails, do not proceed as though passwordless access is available. For hosts requiring a password, use the secure interactive alternative instead:

```bash
ansible -i /etc/kolla/multinode 'control:deployment' \
  -m ansible.builtin.command -a 'id -u' \
  -e '{"ansible_become": true}' --ask-become-pass
```

Enter the password at `BECOME password:`. If passwords differ, one prompt cannot supply all of them: stop and arrange a secure, individually configured credential method rather than storing plaintext passwords. Do not proceed based only on SSH ping.

### 8.2 — Select Kolla's sudo mode

The Kolla 2026.2 CLI's `bootstrap-servers` command does not expose Ansible's `--ask-become-pass` (`-K`) option. If the passwordless check above passed on **every** selected host, set this in the same management-VM terminal:

```bash
export ANSIBLE_BECOME_ASK_PASS=false
```

If an interactive password is required instead, set `ANSIBLE_BECOME_ASK_PASS=true` in that terminal and enter the password only at the resulting prompt. The words `true` and `false` are literal options, not passwords. The setting lasts only in the current shell and its child processes; choose the appropriate mode again in a new terminal. To remove it afterward, run `unset ANSIBLE_BECOME_ASK_PASS`.

### 8.3 — Bootstrap, then check

**Firewall reference:** The Kolla baremetal role can disable UFW and set its default policy to allow when `disable_firewall` is true. Setting `-e disable_firewall=false` on the bootstrap command skips that firewall-management task; it does **not** enable UFW, open ports, or establish that the current firewall rules permit OpenStack traffic. Before enabling a host firewall, inventory the deployed services, required ports, traffic directions, and trusted source networks for the selected Kolla release. Test access and recovery through a console and apply a reviewed least-privilege ruleset; do not enable a default-deny policy on the nodes before the required paths are confirmed. Verify the live UFW state and rules separately on each node. The extra variable is scoped to that command unless configured elsewhere.

To preserve the existing firewall settings during bootstrap, run bootstrap by itself:

```bash
kolla-ansible bootstrap-servers -i /etc/kolla/multinode -e disable_firewall=false
```

If you selected interactive sudo, enter the tested password at the prompt. Wait for the command to finish. It may install packages and change host configuration; it is not a read-only check. If the recap shows any failed or unreachable hosts, stop, examine the error, and do not proceed to prechecks.

Only after bootstrap succeeds, run prechecks. For the default `quay.io/openstack.kolla` test images used by this learning lab, the 2026.2 CLI requires the explicit `--use-test-images` acknowledgment:

```bash
kolla-ansible prechecks -i /etc/kolla/multinode --use-test-images
```

These are testing images, not a production image recommendation. If using a different, approved image registry, review its settings and run the prechecks appropriate to that registry instead of blindly accepting the test-image option. The option applies to prechecks; it does not confirm images are available or guarantee deployment will succeed.

Enter the password again if prompted. Stop if prechecks fail; correct the underlying issue and rerun them. Warnings about hyphens in upstream group names are not by themselves a reason to rename those groups. Kolla/Ansible output can contain service credentials even in skipped task details: do not post full logs. If asking for help, first redact passwords, tokens, cookies, private keys and authorization headers, including encoded credentials; share only the relevant failed task and PLAY RECAP.

**Step 8 is complete when:** bootstrap and prechecks both finish successfully. Only then move to Step 9. Keep this same terminal's selected sudo mode for later Kolla commands, or set it again in a new terminal.

## Step 9 — Deploy OpenStack

Run this step on the management VM with the Kolla virtual environment active. In **this same terminal**, select the verified sudo mode from Step 8 and suppress skipped-task output. For verified passwordless sudo:

```bash
export ANSIBLE_BECOME_ASK_PASS=false
export ANSIBLE_DISPLAY_SKIPPED_HOSTS=false
```

If a password prompt is required, use `ANSIBLE_BECOME_ASK_PASS=true` instead and enter the password only at `BECOME password:`. The values `true` and `false` are literal options, **not** your sudo password. Settings from a launcher or a different terminal do not carry into this shell; if the selected mode does not work, stop and recheck Step 8 before proceeding.

**Credential safety:** Skipped-task suppression reduces output; it does **not** guarantee that passwords, tokens, or other secrets are hidden in successful or failed tasks, warnings, logs, or other output. Do not paste deployment output, configuration, or credentials into chat or Git. If a credential has been exposed, treat it as compromised and plan its coordinated rotation; do not blindly regenerate passwords in an existing deployment.

Deploy the configured Kolla-Ansible release to all three nodes:

```bash
kolla-ansible deploy -i /etc/kolla/multinode
```

This is the step that installs and configures the OpenStack services. It can take a long time while container images are downloaded and services are initialized. Keep the management VM powered on and connected for the duration. If the playbook fails, stop and investigate the failed task locally without sharing raw output; do not rerun destructive disk commands or switch releases to hide an error.

After the first deployment, validate the generated service configuration:

```bash
kolla-ansible validate-config -i /etc/kolla/multinode
```

Completion: deployment and configuration validation finish successfully, and the enabled service containers are running across their assigned hosts.

## Step 10 — Configure the OpenStack CLI and run a small cloud test

For a beginner-friendly, command-by-command explanation of flavors, images, networks, instances and floating IPs, see the [OpenStack CLI walkthrough](OPENSTACK-CLI.md). The procedure below remains the canonical smoke test for this guide.

### 10.1 — Prepare the OpenStack client

Run the Step 10 commands on the management VM as your normal user, in the Kolla virtual environment. For an already configured cloud, a new terminal only needs the following to resume CLI access; do **not** rerun post-deploy or overwrite an existing `clouds.yaml` just to open a new terminal:

```bash
source "$HOME/.venvs/kolla-2026.2/bin/activate"
export OS_CLOUD=kolla-admin
openstack token issue -f value -c expires
```

For a **new installation**, activate the virtual environment before continuing with the one-time client setup below:

```bash
source "$HOME/.venvs/kolla-2026.2/bin/activate"
```

Install the matching OpenStack CLI in the same virtual environment:

```bash
python -m pip install python-openstackclient \
  -c https://releases.openstack.org/constraints/upper/2026.2
```

Generate the client configuration on the management VM. Use the sudo mode verified in Step 8 in this same terminal; for verified passwordless sudo, set `ANSIBLE_BECOME_ASK_PASS=false`. If an interactive password is required, use `true` instead and enter the password only at the local prompt. Then run:

```bash
kolla-ansible post-deploy -i /etc/kolla/multinode
```

**Stop if post-deploy fails.** Continue only after its recap has no failures and `/etc/kolla/clouds.yaml` exists. The following copy overwrites the destination; if it already exists, stop and protect any existing configuration before proceeding. Never display or share either copy: it contains credentials.

The source may be owned by root. Copy it with `sudo`, setting the destination owner back to your normal management account:

```bash
install -d -m 700 "$HOME/.config/openstack"
sudo install -m 600 -o "$USER" -g "$(id -gn)" /etc/kolla/clouds.yaml "$HOME/.config/openstack/clouds.yaml"
export OS_CLOUD=kolla-admin
```

Check authentication without printing the token itself:

```bash
openstack token issue -f value -c expires
```

If authentication fails, stop and troubleshoot before running the remaining cloud checks. Token values, client configuration, and unredacted logs are secrets.

```bash
openstack service list
openstack endpoint list
openstack compute service list
openstack network list
```

### 10.2 — Download and verify the test image

CirrOS is a small image suitable for a disposable smoke test. The commands below download it to your home directory, outside the Git repository, and compare it with the publisher's SHA-256 checksum. They require internet access. Existing image or checksum files are not overwritten; if verification fails, stop and investigate rather than uploading the image.

```bash
mkdir -p "$HOME/images"
cd "$HOME/images"
if [ ! -f cirros-0.6.3-x86_64-disk.img ]; then
  curl -fL -o cirros-0.6.3-x86_64-disk.img https://download.cirros-cloud.net/0.6.3/cirros-0.6.3-x86_64-disk.img
fi
```

If the download reports an error, stop. Then obtain the checksum and verify the image:

```bash
if [ ! -f cirros-0.6.3-SHA256SUMS ]; then
  curl -fL -o cirros-0.6.3-SHA256SUMS https://download.cirros-cloud.net/0.6.3/SHA256SUMS
fi
```

```bash
grep '  cirros-0.6.3-x86_64-disk.img$' cirros-0.6.3-SHA256SUMS | sha256sum -c -
```

The result must end in `OK`. The checksum detects a mismatch with the publisher's file; it is not an independent signature verification. Stop if the checksum download fails, or if verification does not say `OK`.

### 10.3 — Create a private test network

These commands create real OpenStack resources. They do not change the nodes' physical network interfaces. Like choosing a VMware port-group subnet, the address range must not overlap any management, provider, VPN, or other connected network.

The example below uses `10.254.211.0/24`. Use it only after confirming it is unused across those networks; otherwise substitute a confirmed unused private IPv4 subnet in the subnet command. Check existing OpenStack networks and subnets first:

```bash
openstack network list
openstack subnet list
```

If `lab-private` or `lab-private-subnet` already exists, inspect it instead of blindly creating a duplicate. Create the network:

```bash
openstack network create lab-private
```

Only if that succeeds, create its subnet and DHCP service:

```bash
openstack subnet create lab-private-subnet \
  --network lab-private --subnet-range 10.254.211.0/24 --dhcp
```

Stop if either command fails. This network has no external router or floating IP; the following test checks VM boot, not internet access.

### 10.4 — Create the VM size and upload the image

A flavor is the VM size, similar to a VMware VM hardware specification. This one requests 1 vCPU, 512 MB RAM, and a 1 GB root disk. Check for existing names first; if either exists, inspect it rather than creating a duplicate:

```bash
openstack flavor list
openstack image list
```

Create the flavor:

```bash
openstack flavor create lab.tiny --vcpus 1 --ram 512 --disk 1
```

After it succeeds, upload the verified image to Glance, the OpenStack image library. The image is private to this project, not public:

```bash
openstack image create lab-test-image \
  --file "$HOME/images/cirros-0.6.3-x86_64-disk.img" \
  --disk-format qcow2 --container-format bare --private
```

Confirm its status is `active` before proceeding:

```bash
openstack image show lab-test-image -c status
```

### 10.5 — Boot and check the test VM

Check that a VM named `lab-smoke` does not already exist:

```bash
openstack server list
```

Create it using the flavor, image, and private network. `--wait` waits for the create operation to complete; do not rerun it just because the VM is still building.

```bash
openstack server create lab-smoke \
  --flavor lab.tiny --image lab-test-image --network lab-private --wait
```

Check the final status:

```bash
openstack server show lab-smoke -c status -c addresses
```

The target status is `ACTIVE`. If the command fails or the VM reports `ERROR`, stop and investigate the redacted error; do not create another VM. `ACTIVE` confirms the VM boot request completed, but does not by itself prove guest connectivity. No SSH key or external connectivity is configured by this smoke test.

Base VM completion: authentication, service and endpoint checks succeed, and the sandbox VM reaches `ACTIVE` on the private network. Continue to 10.6 when you want to test a floating IP; it is a separate network configuration, not a requirement for the boot-only test.

### 10.6 — Add a floating IP and a security group

A floating IP provides an address on the provider network for reaching the VM. A Neutron router connects that network to the private subnet. A security group acts as the VM port's firewall. The path looks like this:

```text
trusted workstation -> provider network / floating IP -> Neutron router
  -> lab-private -> VM port security group -> lab-smoke
```

A floating IP can be a **private LAN address**, not a public Internet address. Outbound access can work without a floating IP when the router provides SNAT and the upstream gateway, DNS and egress rules work. Conversely, assigning a floating IP does not by itself make SSH or Internet access work.

#### Check the prerequisites

Run the OpenStack commands on the management VM in the environment from 10.1. These checks do not create resources:

```bash
openstack network list --long
openstack subnet list --long
openstack router list
openstack server show lab-smoke
openstack port list --server lab-smoke --long
openstack security group list
openstack floating ip list
```

Inspect any existing matching network, subnet, router, VM port and security group before creating another. Note the VM's private fixed IPv4 address and whether the subnet is already attached to a router. Security-group rules are additive across all groups on a port; inspect existing groups and rules as well as the new group. Review effects on existing workloads before changing a shared router or VM port.

**Stop until the Step 4 network plan is confirmed:** the provider switch/VLAN and uplink, Neutron physical-network mapping and network type, external CIDR and upstream gateway, and a dedicated address allocation pool excluded from DHCP and all static assignments. Reserve enough addresses for the router gateway and floating IP. A provider NIC showing link is not proof of upstream connectivity. Confirm your trusted SSH source address as seen by the VM's network, and confirm that guest SSH access and credentials are ready. The boot-only `lab-smoke` example did not inject an SSH key; attaching a security group later does not add one. Use an approved console or other existing secure access to provision a key, or plan a separately approved replacement VM; do not publish private keys or passwords.

The examples below create real cloud resources. Replace every `<...>` placeholder with a verified value before running a command. Stop if a command fails. Creating Neutron resources does not configure the physical switch, DHCP server or upstream router.

For a new lab, set the names below in the **same management terminal**. To reuse an existing resource, replace the appropriate value with its verified ID and **skip its creation command**. Check the exact target before every operation; do not assume a reused router, subnet or group is dedicated to this test. Record the VM port's existing security groups and floating-IP associations before making changes, and record which resources you create and attach.

```bash
EXT_NET='lab-external'
EXT_SUBNET='lab-external-subnet'
ROUTER='lab-router'
PRIVATE_SUBNET='lab-private-subnet'
ACCESS_GROUP='lab-vm-access'
VM='lab-smoke'
VM_PORT='<verified-vm-port-id>'
```

Use unique IDs in these variables if names are ambiguous. Replace the `VM_PORT` placeholder with the ID of the intended VM port and inspect it with `openstack port show "$VM_PORT"`. Record its current group IDs before making changes, and stop if concurrent changes are occurring. When reusing a security group, inspect its existing rules and whether it is already attached; do not add duplicate rules or claim that the group is dedicated to this VM. The floating-IP example below allocates a **new** address; using an existing floating IP needs its own ownership and impact review.

#### Create an external network and router if needed

This example is **only for an approved flat provider network**. A VLAN network needs the verified VLAN segment instead; do not use the flat example for it. Verify the Neutron physical-network mapping on the hosts first.

```bash
openstack network create --external --provider-network-type flat \
  --provider-physical-network '<verified-physnet>' "$EXT_NET"
```

Only if the network exists and the external subnet does not, create the subnet. The address pool must be reserved for Neutron and must include enough free addresses for the router and floating IP:

```bash
openstack subnet create --network "$EXT_NET" \
  --subnet-range '<external-cidr>' --gateway '<upstream-gateway>' \
  --allocation-pool start='<pool-start>',end='<pool-end>' \
  --no-dhcp "$EXT_SUBNET"
```

Inspect the resulting network and subnet. If the private subnet is already attached to a suitable router, set `ROUTER` to that router's verified ID and inspect it; **skip creation, gateway changes and subnet attachment** unless separately reviewed and approved. Otherwise, create a dedicated router and attach the existing private subnet:

```bash
openstack router create "$ROUTER"
openstack router set --external-gateway "$EXT_NET" "$ROUTER"
openstack router add subnet "$ROUTER" "$PRIVATE_SUBNET"
```

For either path, inspect the router and ports:

```bash
openstack router show "$ROUTER"
openstack port list --router "$ROUTER"
```

Run each line only if the previous one succeeds. Check that the router's gateway port received an address on the intended external subnet. If the external network has multiple subnets, verify gateway subnet selection; do not assume it. Check the router's external gateway and SNAT settings before testing outbound traffic.

#### Allow only the access you need

Choose a trusted IPv4 source CIDR, preferably one workstation's `/32`, based on the address actually seen by the provider network. For example, VMware NAT can change the source. If the selected group already exists, skip this creation block and inspect its rules instead; changing a shared group affects every port using it. Otherwise create a new group and permit inbound SSH and ping only from that source:

```bash
openstack security group create "$ACCESS_GROUP"
openstack security group rule create --ingress --ethertype IPv4 \
  --protocol tcp --dst-port 22 --remote-ip '<trusted-source-cidr>' "$ACCESS_GROUP"
openstack security group rule create --ingress --ethertype IPv4 \
  --protocol icmp --remote-ip '<trusted-source-cidr>' "$ACCESS_GROUP"
```

Inspect the selected group's rules:

```bash
openstack security group rule list "$ACCESS_GROUP"
```

Only if the reviewed group is **not already attached to this port**, attach it and record that this exercise added the association:

```bash
openstack port set --security-group "$ACCESS_GROUP" "$VM_PORT"
openstack port show "$VM_PORT"
```

This operation targets the selected port. Compare its resulting groups with the recorded original list. Adding this group does not remove or restrict the port's existing groups. Confirm effective rules, port security, guest firewall, SSH service and credentials before treating the VM as reachable. Do not open SSH to `0.0.0.0/0` for convenience.

#### Allocate, associate and verify

Allocate a floating IP from the confirmed external subnet. Record the returned address and ID; do not run the allocation again simply because association fails:

```bash
openstack floating ip create --subnet "$EXT_SUBNET" "$EXT_NET"
```

Use the returned address, the verified VM port and its fixed IPv4 address. This selects the intended port explicitly, even when the VM has multiple ports:

```bash
openstack floating ip set --port "$VM_PORT" --fixed-ip-address '<vm-fixed-ip>' \
  '<floating-ip>'
openstack floating ip show '<floating-ip>'
openstack server show "$VM"
openstack port list --server "$VM" --long
```

Check that the floating IP shows the intended fixed IP, VM port and router. From a host in the approved source CIDR with a route to the provider network, test `ping <floating-ip>` and then `ssh <guest-user>@<floating-ip>` with your authorized key. A failed ping can be upstream ICMP filtering; a successful API association alone does not prove network or guest access. From the guest console, separately test the gateway, external IP connectivity and DNS. External firewall rules, upstream NAT and DNS can each affect the result.

If rollback is needed, first inspect the floating IP. **Only if this exercise associated it and it still points to the recorded port**, remove that association:

```bash
openstack floating ip unset --port '<floating-ip>'
```

Then, only if this exercise allocated the address and it is unassociated, release it. A failed association does not require a disassociation first:

```bash
openstack floating ip delete '<floating-ip>'
```

Only if this exercise added the security group to the **same recorded port**, remove that port association. Never remove a group that was already attached before the exercise. Stop if the port's associations have changed unexpectedly; review concurrent changes first:

```bash
openstack port unset --security-group "$ACCESS_GROUP" "$VM_PORT"
openstack port show "$VM_PORT"
```

Review ownership and dependencies before deleting any network, subnet, router or security group. Do not remove a gateway or interface from a shared router without a separate impact review. Do not run Kolla's `init-runonce` blindly; its example networks and addresses may conflict with the real network plan.

Floating-IP completion: the VM remains `ACTIVE`, the floating IP is associated with the expected port, and permitted inbound and outbound tests work from the intended networks. Record any test that was not performed.

## Step 11 — Plan local SSD storage for Cinder

This lab uses a separate SATA SSD on each of the three nodes; the NVMe disks run Ubuntu. The intended Cinder backend is local LVM, not Ceph. Think of each SSD as a separate local datastore: the three disks do **not** become a replicated or shared pool, and a node failure can make that node's volumes unavailable. Snapshots are not a substitute for a tested backup.

### 11.1 — Inspect each SSD before changing it

On **each storage candidate**, run these read-only commands. Record the model, serial or stable `/dev/disk/by-id/` identity, partitions, existing volume groups and logical volumes. Do not rely on `/dev/sda` staying the same across boots:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL,SERIAL
sudo pvs -o pv_name,vg_name,pv_size,pv_free
sudo vgs -o vg_name,vg_size,vg_free
sudo lvs -a -o vg_name,lv_name,lv_size,lv_attr,data_percent,metadata_percent,pool_lv
```

**Stop if the disk already has a filesystem, partition, PV, VG or other data.** Investigate and preserve it. If `cinder-volumes` and its thin pool already exist, inspect their health and contents; do **not** rerun `pvcreate` or `vgcreate` on them. An empty `storage` inventory group does not prove the disks are unused. Also verify the NVMe OS disk separately so it cannot be mistaken for the SATA SSD.

Before any disk initialization or reconfiguration, identify the exact device on each host, confirm a verified backup or snapshot covers all data at risk, and agree on the rollback. Initializing a disk can destroy its existing metadata and data; an untested archive is not a verified restore.

### 11.2 — Decide how Cinder will use the three disks

Kolla's LVM backend documentation warns about multi-controller configurations. Its multi-host `cinder-volume` precheck also expects a cluster configuration; local LVM is not replicated shared storage. Do not simply add three hosts to `[storage]`, set a shared cluster name, or bypass the precheck and assume it creates three independent, safe backends. Review the installed Kolla release's inventory, Cinder driver support and a tested per-host backend design first. If that design is not validated, keep Cinder disabled and the existing SSD data untouched; a single explicitly chosen LVM backend is a simpler lab alternative, subject to the same checks.

Check both inventory groups before choosing even one storage host: the installed precheck counts `cinder-volume`, while LVM service placement may use `cinder-volume-lvm`. In a stock multinode inventory, `cinder-volume` can inherit all three control hosts even when the LVM group has only one storage host. A single selected storage node therefore does not by itself guarantee prechecks pass. Inspect the installed release's actual group mappings and precheck; do not set a cluster name merely to get past it. A VG existence check alone also does not prove a backend is safe or usable.

Once a design is approved, map only the selected real hosts into the release-matched inventory. The sample `storage01` is not a real host. Review the configuration, backup, resource impact and deployment plan before enabling Cinder or running Kolla prechecks and deployment. The installed Kolla defaults also enable the optional Cinder backup service and select a Ceph backup driver; review and explicitly configure or disable that service for a lab without Ceph rather than assuming the defaults fit. The [Kolla-Ansible Cinder guide](https://docs.openstack.org/kolla-ansible/2026.2/reference/storage/cinder-guide.html) explains the LVM backend and its multi-controller warning; use the documentation matching the installed release.

### 11.3 — Verify a deployed backend

After a separately approved deployment, check that the expected `cinder-volume` services and backend pools are registered. Create one disposable volume, attach it to a test VM, verify guest access, detach it and test recovery according to the approved procedure. Check all intended backend hosts; registering a service does not prove its storage can be used. Do not call the three local SSDs highly available.

Completion: the chosen backend and its failure limits are documented, the expected services and pools are visible, and a disposable volume has been created, attached and detached successfully. Until then, this is a storage plan, not a working Cinder deployment.

## Step 12 — Add Terraform after the manual cloud test

See the [Terraform and CI/CD guide](TERRAFORM-AND-CI.md) for a small network example that can be validated without cloud credentials or API access, and an explanation of what the automated checks do and do not prove.

Install Terraform using [HashiCorp’s official installation instructions](https://developer.hashicorp.com/terraform/install). Use the OpenStack provider from the [Terraform Registry](https://registry.terraform.io/providers/terraform-provider-openstack/openstack/latest). Do not use Terraform until the manual network and instance test in Step 10 succeeds.

Use an application credential with only the permissions required for a sandbox project. Keep the credential in a protected local `clouds.yaml` or secret manager, and configure the provider to use the named cloud rather than embedding a password in `.tf` files. Start with:

1. Review the provided [`terraform/network`](../terraform/network/main.tf) example in a separate checkout; it declares a provider and a new network, not a subnet.
2. From that directory, run `terraform fmt -check`, `terraform init -backend=false -input=false -lockfile=readonly`, and `terraform validate`. Initialization downloads the provider; these checks do not contact the cloud.
3. Before any plan, choose the correct project, credentials and protected state backend. After configuring the backend, initialize it explicitly using the [Terraform backend instructions](https://developer.hashicorp.com/terraform/language/backend); the earlier `-backend=false` validation did not configure it. Resources manually created in Step 10 are **not** automatically managed by Terraform; do not adopt, recreate or import them without a reviewed plan.
4. Review `terraform plan` before any `apply`; both can interact with the real cloud and state.
5. Verify any resulting resources. `terraform destroy` deletes resources tracked by the selected state; only consider it after confirming the state, disposable targets, backups and impact.

Never commit `.terraform/`, `*.tfstate`, saved plans, application credentials, or secret-bearing `clouds.yaml` files.

## Step 13 — Enable Prometheus and Grafana

Kolla-Ansible can deploy Prometheus and Grafana as part of the cloud. On the management VM, activate the Kolla virtual environment and review the current monitoring targets without changing anything:

```bash
source "$HOME/.venvs/kolla-2026.2/bin/activate"
ansible-inventory -i /etc/kolla/multinode --graph monitoring
```

After the core deployment is stable, first add one or more real host aliases to `[monitoring]` in `/etc/kolla/multinode`, preserving the upstream child-group mappings. The copied sample’s `monitoring01` is not a real host; replace it with a chosen host. If no monitoring host is selected, keep Prometheus and Grafana disabled and do not run this step’s deployment commands.

Then add these settings to `/etc/kolla/globals.yml`:

```yaml
enable_prometheus: true
enable_grafana: true
```

Then apply the configuration through Kolla-Ansible. Activate the Kolla virtual environment and select the verified sudo mode in this terminal as described in Step 8. This is a **cloud configuration change**, not a read-only monitoring check: review the targets, dependencies, impact, and backup before proceeding. For the guide's default test-image registry, explicitly acknowledge test images for prechecks:

```bash
kolla-ansible prechecks -i /etc/kolla/multinode --use-test-images
```

Stop if prechecks fail. For a different, approved registry, review whether that option is appropriate. Only after prechecks succeed, run:

```bash
kolla-ansible deploy -i /etc/kolla/multinode
```

Kolla output can contain secrets, including in failed tasks; do not paste raw output into chat or Git. Follow the credential-safety guidance in Step 9.

Keep the dashboards and endpoints on the management network unless a separate, secured access path is deliberately configured. Confirm that Prometheus has live targets before relying on Grafana dashboards or alerts. Add host and OpenStack service metrics gradually; a dashboard without verified data is not monitoring.

Completion: Grafana and Prometheus are reachable through the intended management path, targets are up, and the dashboards show current host/service data.

## Operations — Shutdown, power-on and recovery

For the recurring operator procedure after installation, see [Shutdown, power-on and recovery](SHUTDOWN-AND-RECOVERY.md). It includes a read-only, table-form service overview, the full health checks, and a confirmed single-service manual restart option, plus guidance when the database or an API is unavailable. These operational procedures are separate from the numbered installation steps.

## Final completion checklist

- [ ] Ubuntu Server 24.04 LTS is installed on the management VM and all three nodes.
- [ ] OpenSSH and key-based access were installed/configured from the clean baseline.
- [ ] Kolla-Ansible and its Ansible dependencies run from the release-matched virtual environment, with the installed versions recorded.
- [ ] All three nodes are in the `control`, `network`, and `compute` groups.
- [ ] Hostnames, management addresses, provider NICs, and the reserved VIP match the written network plan.
- [ ] Kolla bootstrap, prechecks, deploy, and configuration validation succeed.
- [ ] The OpenStack CLI authenticates through the VIP and a sandbox instance boots.
- [ ] Optional Cinder, Terraform, and Grafana work is documented and tested only after the base cloud is stable.
- [ ] Secrets, local evidence, and Terraform state remain outside Git.
