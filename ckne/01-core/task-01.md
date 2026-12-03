Operations needs evidence of how Pod `probe` got its address. Write `~/ckne/labipam.json` with `node`, `address` (the Pod IP) and `allocation` (the node's IPv4 Pod CIDR).

<details>
<summary>Guidance and verification</summary>

Find the Pod with `kubectl -n labipam get pod probe -o wide`. Read the assigned node's `spec.podCIDR`. If Cilium owns allocation, inspect the matching `CiliumNode.spec.ipam.podCIDRs`. Record the observed values in the requested JSON.

[Reference](https://kubernetes.io/docs/concepts/cluster-administration/networking/)

</details>
