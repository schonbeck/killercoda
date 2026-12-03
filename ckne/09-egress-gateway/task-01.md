Make outbound requests from Pod `sender` to the lab HTTP destination leave via the node labeled `role=egress`. Get the destination and expected source addresses from `~/ckne/egress-addresses.json`.

<details>
<summary>Theory</summary>

A Cilium egress gateway sends traffic from selected Pods to matching external destinations through a chosen node. Source NAT gives that traffic a predictable source address. External systems can use that address for firewall rules or allowlists.

</details>

<details>
<summary>Guidance and verification</summary>

Use a cluster-wide `CiliumEgressGatewayPolicy`. Match the sender's Pod label and namespace, specify the destination as a /32, and select the egress node by `role: egress` using device `eth0`. The lab HTTP server returns the source IP it observed.

[Reference](https://docs.cilium.io/en/stable/network/egress-gateway/egress-gateway/)

</details>
