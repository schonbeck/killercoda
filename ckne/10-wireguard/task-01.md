Enable Cilium WireGuard for Pods and node-level traffic in this two-node cluster. Both agents should report an encryption peer, and Pod `primary` must still reach Pod `secondary`.

<details>
<summary>Theory</summary>

WireGuard creates encrypted tunnels between peers. Cilium can use those tunnels to protect traffic between Pods on different nodes. An additional node-encryption setting extends protection to eligible host-network traffic.

</details>

<details>
<summary>Guidance and verification</summary>

Upgrade Cilium with the same chart version and existing configuration. Set `encryption.enabled=true`, `encryption.type=wireguard`, and `encryption.nodeEncryption=true`. Inspect the agent's `cilium-dbg encrypt status` on each node.

[Reference](https://docs.cilium.io/en/stable/security/network/encryption-wireguard/)

</details>
