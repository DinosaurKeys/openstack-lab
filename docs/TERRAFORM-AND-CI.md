# Terraform and CI/CD for the OpenStack lab

[← OpenStack CLI](OPENSTACK-CLI.md) | [Full installation guide](FULL-INSTALLATION-GUIDE.md) | [Home](../README.md)

## Why Terraform?

Kolla-Ansible deploys the OpenStack cloud. Terraform uses an OpenStack provider to describe resources **inside** that cloud. This repository's [`terraform/network`](../terraform/network/main.tf) is a small learning example: it declares one tenant network, not a complete subnet, router or application. The example is validated without cloud access; initialization downloads the provider, and it has **not** been applied by this guide.

## Validate the example

On your own workstation with Terraform installed, run from a clone of this repository:

```bash
cd terraform/network
terraform version
terraform fmt -check
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
```

`terraform init` downloads the locked provider and writes local `.terraform` working data. `terraform validate` checks the configuration and provider schema; it does not authenticate, reach OpenStack, create a network, or prove that a plan or deployment will succeed. Review third-party provider provenance and versions before use.

## Before using Terraform with a real cloud

After the manual smoke test in [installation Step 10](FULL-INSTALLATION-GUIDE.md#step-10--configure-the-openstack-cli-and-run-a-small-cloud-test), use a disposable project and least-privilege application credentials. Store credentials in a protected cloud configuration or secret manager, **never** in `.tf` files or Git. Plan a secure state backend, backups, access controls and cleanup. State and saved plans can contain sensitive data.

`terraform plan` can contact the cloud and read or refresh state. `terraform apply` can create, modify or replace resources, and `terraform destroy` can delete data. Review the correct workspace, account, state, resource ownership and full plan before making changes; the example should not be used to adopt or modify existing networks without a separate plan. CI never runs `plan`, `apply` or `destroy`.

## What the GitHub Actions pipeline does

The [workflow](../.github/workflows/ci.yml) runs on pushes, pull requests and manual dispatch with read-only repository permissions:

1. Run automated tests and check local Markdown file links.
2. Check Terraform formatting, install the locked OpenStack provider without configuring a backend, and validate the example.
3. Scan Git history for likely secrets using Gitleaks.
4. After the checks pass on `main`, package the tracked guide as a downloadable workflow artifact.

A successful run proves only those checks. It does **not** deploy an OpenStack cloud, verify the full installation guide, validate a live Ansible inventory, prove end-to-end HA or guarantee there are no secrets. A GitHub Actions artifact is delivery of a guide bundle, not continuous deployment to the cloud. Never run untrusted pull-request code on a runner with private-lab access.

## Check the pipeline on GitHub

1. Open the repository and select **Actions**.
2. Select **OpenStack Lab CI** and open the latest run.
3. Expand each job to inspect the result; green means the listed checks passed.
4. On a successful main-branch run, download **openstack-lab-guide** from the run's artifacts before its retention expires.

With GitHub CLI installed and authenticated:

```bash
gh run list --repo DinosaurKeys/openstack-lab --limit 5
```

To inspect one run non-interactively, replace `RUN_ID` with its numeric ID:

```bash
gh run view RUN_ID --repo DinosaurKeys/openstack-lab
```

## References

- [Terraform OpenStack provider](https://registry.terraform.io/providers/terraform-provider-openstack/openstack/latest/docs)
- [Terraform state security](https://developer.hashicorp.com/terraform/language/state/sensitive-data)
- [GitHub Actions documentation](https://docs.github.com/en/actions)
