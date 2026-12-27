---
title: shint in CI and automation
lead: shint is made for scripts: every command exits 0 when its check passed, 1 when it failed and 2 when it was used wrongly, and takes --json for a machine-readable result.
description: shint is made for scripts: every command exits 0 when its check passed, 1 when it failed and 2 when it was used wrongly, and takes --json for a machine-readable result.
section: Project
order: 2
nav: In CI and automation
---

shint is made for scripts: every command exits `0` when its check passed, `1` when it failed and `2` when it was used wrongly, and takes `--json` for a machine-readable result. A failing check fails the step it runs in - no parsing needed. The examples below use the latest release; **pin a version** (a release tag, or an image tag such as `4.5.2`) in anything you depend on.

What each command checks, and its flags, is in the [documentation](https://shint.dmarts.app/docs/usage.html). This page is about wiring shint into other tools, which change on their own schedule.

## GitHub Actions

Download the binary, check that it is the one the shint release workflow built, and run checks as steps:

```yaml
jobs:
  smoke:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Install shint
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          curl -fsSLo shint https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.amd64
          gh attestation verify shint --repo dmartsapp/shint   # genuine: built by dmartsapp/shint's release workflow
          chmod +x shint && sudo mv shint /usr/local/bin/

      - name: The database port is reachable
        run: shint telnet db.example.com 5432

      - name: The site answers with a status below 400
        run: shint web --json https://www.example.com/ | jq -e '.stats[0].status_code < 400'

      - name: The certificate is good for at least 14 more days
        run: shint tls www.example.com --fail-days 14
```

`web` treats any HTTP response as a completed request (as `curl` does without `-f`), so a `404` or `500` exits `0`; the `jq -e` step turns the status into the check. `gh attestation verify` needs the GitHub CLI, which GitHub's runners have; see [Verify your download](https://shint.dmarts.app/docs/install.html#verify-your-download).

## GitLab CI

The shint image is distroless - it has no shell - so GitLab cannot run a `script:` in it. Download the binary into any small image instead:

```yaml
network-checks:
  image: alpine:3.21
  script:
    - apk add --no-cache curl jq
    - curl -fsSLo /usr/local/bin/shint https://github.com/dmartsapp/shint/releases/latest/download/shint.linux.amd64
    - chmod +x /usr/local/bin/shint
    - shint telnet db.example.com 5432
    - shint tls www.example.com --fail-days 14
```

## Kubernetes: a one-off debug pod

Check from inside the cluster - what a pod sees, through the cluster's DNS and network policies:

```bash
kubectl run shint --rm -it --restart=Never --image=ghcr.io/dmartsapp/shint:latest -- telnet my-service.my-namespace 5432
kubectl run shint --rm -it --restart=Never --image=ghcr.io/dmartsapp/shint:latest -- dns my-service.my-namespace.svc.cluster.local
kubectl run shint --rm -it --restart=Never --image=ghcr.io/dmartsapp/shint:latest -- web http://my-service.my-namespace:8080/healthz
```

The image runs as a non-root user and needs no extra capabilities. Add `-n <namespace>` to run the pod where its network policies apply. `ping` depends on the node's `net.ipv4.ping_group_range` setting; `telnet` and `web` work everywhere.

## Docker

```bash
docker run --rm ghcr.io/dmartsapp/shint:latest telnet example.com 443
docker run --rm ghcr.io/dmartsapp/shint:latest web https://example.com --json
```

The same image is on Docker Hub as `farhansabbir/shint`. See [Docker](https://shint.dmarts.app/docs/install.html#docker) for the tags.

## cron: a daily certificate check

```bash
0 7 * * * /usr/local/bin/shint tls www.example.com --fail-days 21 > /tmp/shint-tls.log 2>&1 || cat /tmp/shint-tls.log
```

`--fail-days` makes expiry a check: exit `1` when a certificate expires within that many days. `--warn-days` only prints a warning (30 days by default).

## Ansible

A check fails its task when shint exits non-zero:

```bash
ansible webservers -m ansible.builtin.command -a "shint telnet db.example.com 5432"
```

```yaml
- name: The database is reachable from every web server
  ansible.builtin.command: shint telnet db.example.com 5432
  changed_when: false
```

shint has to be installed on the hosts: the [apt and dnf packages](https://shint.dmarts.app/docs/install.html) or the single binary.
