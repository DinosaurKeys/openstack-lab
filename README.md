<div align="center">

# OpenStack Lab

### Full installation guide for a three-node, HA-oriented OpenStack learning lab

[![Docs](https://img.shields.io/badge/docs-full%20installation-2563eb?style=for-the-badge)](docs/FULL-INSTALLATION-GUIDE.md)
[![Ansible](https://img.shields.io/badge/deployment-Kolla--Ansible-111827?style=for-the-badge&logo=ansible)](https://docs.openstack.org/kolla-ansible/)
[![CI](https://github.com/DinosaurKeys/openstack-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/DinosaurKeys/openstack-lab/actions/workflows/ci.yml)

**Start with clean Ubuntu systems. Install the prerequisites, then build the cloud in order.**

</div>

This repository documents a from-scratch installation using Ubuntu Server 24.04 LTS and Kolla-Ansible. It is an operator-run procedure, not a one-command installer. Follow the [Full Installation Guide](docs/FULL-INSTALLATION-GUIDE.md) from Step 1; it deliberately assumes SSH and Ansible still need to be installed, even if they happen to exist on the current management VM. This clean-install target is a **proposed three-node physical layout**, not a map or current health report of the separate VM-based lab on standalone Proxmox hosts. The exact public guide has not been verified as a complete fresh build; adapt and validate each step before use.

## Learning path

1. **Understand the design:** review the [architecture](docs/architecture.md) and resource/network boundaries below.
2. **Build the cloud:** follow the [13-step installation guide](docs/FULL-INSTALLATION-GUIDE.md) in order on a new, isolated lab.
3. **Explore OpenStack:** use the beginner-friendly [CLI walkthrough](docs/OPENSTACK-CLI.md) to understand images, flavors, networks, instances and floating IPs.
4. **Learn infrastructure as code:** validate the [Terraform network example](terraform/network/main.tf) and read the [Terraform and CI/CD guide](docs/TERRAFORM-AND-CI.md).
5. **Operate and recover:** review the [shutdown and recovery guide](docs/SHUTDOWN-AND-RECOVERY.md), scope changes carefully, and test recovery before relying on it.

The GitHub Actions workflow checks code and documentation and delivers a guide artifact; it does **not** deploy or connect to a cloud. Passing CI does not prove a successful installation, failover or storage HA.

## Target lab

| System | Target address | Kolla-Ansible roles |
|:--|:--|:--|
| Management VM | Separate, unique address | Deployment host; Git, SSH, Ansible, Kolla-Ansible, OpenStack CLI |
| Node 1 | `NODE1_MGMT_IP` | Control + network + compute |
| Node 2 | `NODE2_MGMT_IP` | Control + network + compute |
| Node 3 | `NODE3_MGMT_IP` | Control + network + compute |

The target hosts are a small learning environment, not production sizing. Confirm CPU, memory, disk, and network capacity against the Kolla-Ansible support matrix before deployment.

[![OpenStack lab architecture and 13-step full-installation map](diagrams/openstack-full-installation.svg)](diagrams/openstack-full-installation.svg)

_Visual overview only. Follow the [Full Installation Guide](docs/FULL-INSTALLATION-GUIDE.md) for the authoritative procedure and commands._

## Start here

1. Install Ubuntu Server 24.04 LTS on the management VM and all three nodes.
2. Follow every numbered step in [`docs/FULL-INSTALLATION-GUIDE.md`](docs/FULL-INSTALLATION-GUIDE.md), including installing OpenSSH and Ansible from a clean baseline.
3. Use the [architecture page](docs/architecture.md) to understand the target roles and network paths; it is a reference, not a second procedure.

## Important network and storage boundaries

- Replace each `NODE*_MGMT_IP` placeholder with a unique management address reserved outside DHCP.
- The guide requires a reserved internal VIP; choose an unused address on the management subnet before deployment.
- The baseline network design uses the management interface for host/API traffic and tunnels, and a separate provider interface for Neutron Layer-2 networking. The provider NIC must not have a configured provider-subnet address or default route; an automatic IPv6 link-local address may still appear. An isolated provider network has no Internet access; floating IPs may still be reachable from systems with a suitable path to that isolated network. Access beyond it requires appropriate routing and firewall rules.
- If you want management, tunnel, and provider traffic on three separate physical networks, add a third NIC per node before following the network procedure.
- Do not initialize or erase disks for Cinder until a dedicated device has been positively identified and the chosen storage backend and recovery plan are documented. Local LVM is not a replicated, highly available storage backend.
- Never commit passwords, private keys, generated Kolla passwords, cloud credentials, Terraform state, or local evidence.

## Repository map

| Path | Purpose |
|:--|:--|
| `docs/FULL-INSTALLATION-GUIDE.md` | Canonical 13-step clean-install procedure |
| `docs/architecture.md` | Target roles, network design, and service flow |
| `docs/AUTOMATION-APPROACH.md` | Safe automation and troubleshooting conventions |
| `docs/ANNEX-GITHUB-AUTH.md` | GitHub SSH authentication and safe push reminder |
| `docs/OPENSTACK-CLI.md` | Beginner-friendly command-by-command CLI walkthrough |
| `docs/TERRAFORM-AND-CI.md` | Terraform example, validation and CI/CD boundaries |
| `diagrams/openstack-lab-architecture.svg` | Target topology diagram |
| `diagrams/openstack-full-installation.svg` | Privacy-safe architecture and ordered installation overview |
| `ansible/ansible.cfg` | Project Ansible defaults |
| `ansible/playbooks/ensure-time-sync.yml` | Read-only host/time audit by default; optional configurable timezone and Chrony remediation |
| `terraform/network/` | Educational OpenStack network configuration; validate without cloud access |
| `.github/workflows/ci.yml` | Automated repository checks and downloadable guide artifact |

## Safety

- Use local console or another recovery path before changing node networking.
- Replace example interface names and network ranges with the values chosen during the installation; never guess a NIC, subnet, gateway, VIP, or disk.
- The baseline does not enable API TLS; credentials and API traffic can be exposed. Use it only on a trusted isolated test network, and configure HTTPS and client CA trust before broader use; see [Step 7](docs/FULL-INSTALLATION-GUIDE.md#step-7--configure-kolla-globals-and-generated-passwords). Backend TLS is a separate boundary.
- Keep Kolla-generated configuration and secrets under `/etc/kolla` with restrictive permissions; do not commit them.
- Test HA only after a successful deployment, with no important workloads running and a documented recovery path.

## License

No license file is currently included. Until one is added, others do not have an explicit license grant to reuse, modify, or redistribute this repository.
