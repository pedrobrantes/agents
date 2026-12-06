---
name: gvisor
description: Guide for isolating untrusted AI agent code execution and tool containers using Google gVisor (runsc) user-space kernel sandboxing on native Linux, Docker, and Kubernetes.
---

# Google gVisor (`runsc`) Agent Sandboxing

gVisor (`https://gvisor.dev/`) is an open-source, OCI-compatible user-space application kernel (`runsc`) developed by Google that intercepts container syscalls instead of passing them directly to the host Linux kernel—closing container-escape risks when AI agents generate and execute untrusted code.

## Isolation Model & Environment Caveats

```mermaid
flowchart LR
    AGENT["Untrusted Agent Tool / Code"] -->|"Syscall"| SENTRY["gVisor Sentry (User-Space Kernel)"]
    SENTRY -->|"Minimal Filtered Syscalls + Gofer File Proxy"| HOST["Host Linux Kernel / Rootfs"]
```

- **Native Linux vs WSL2 Limitation:** `runsc` is built for **native Linux** servers (such as bare-metal Arch Linux, Ubuntu VPS, Cloud Run, or GKE Sandbox). Do NOT expect standard gVisor KVM/ptrace platforms to work out-of-the-box inside nested WSL2 without custom kernel support; develop/test container specs cleanly on Linux hosts or GKE Sandbox.

## Hardening Best Practices for Agent Sandboxes

1. **Enable Explicitly per Workload:** Configure Docker (`--runtime=runsc`) or Kubernetes `RuntimeClass` (`gvisor`) specifically for code-execution sandboxes while keeping trusted control planes on standard runtimes.
2. **Defense in Depth Remains Mandatory:** Combine `runsc` with `--read-only` rootfs, `--cap-drop=ALL`, strict egress network policies (blocking metadata IPs like `169.254.169.254` and internal LAN/Tailscale ranges), CPU/RAM cgroup caps, and wall-clock execution timeouts.
3. **Never Mount Sensitive Host Paths:** Isolate agent sandboxes in disposable scratch directories (`--network=none` unless explicitly allowlisted); never bind-mount `~/.ssh`, `~/.config/sops`, or `.git` credential helpers into sandboxed containers.
4. **Watch I/O-Heavy Workloads:** Syscall interception adds overhead on metadata-heavy filesystem operations (e.g., massive `node_modules` installs); pre-bake base dependencies into read-only layers when optimizing cold-start latency.

## Live Documentation Protocol

1. Query `context7` MCP (`google/gvisor`) or inspect `https://gvisor.dev/docs/` for current platform flags (`systrap` vs `kvm`), filesystem overlay options, and Docker/containerd integration guides.
2. Check installed `runsc --version` and host Linux kernel support (`runsc do echo ok`) on the target server before rolling out config changes.
