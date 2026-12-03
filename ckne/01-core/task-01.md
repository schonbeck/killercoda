Find the node running Pod `probe` in namespace `labipam`, the Pod's IPv4 address, and the node's IPv4 Pod CIDR.

Save the answer in `~/ckne/labipam.txt` as plain text with one value per line in the order shown. Replace each placeholder, including the angle brackets, with the value you found.

```text
<node-name>
<pod-ipv4-address>
<node-ipv4-pod-cidr>
```

<details>
<summary>Theory</summary>

IP address management (IPAM) assigns addresses to Pods. A Pod CIDR is a range reserved for Pod addresses. When IPAM allocates ranges per node, multiple Pods on a node can draw addresses from that node's range.

</details>

<details>
<summary>Guidance and verification</summary>

Find the Pod with `kubectl -n labipam get pod probe -o wide`. Read the assigned node's `spec.podCIDR`. If Cilium owns allocation, inspect the matching `CiliumNode.spec.ipam.podCIDRs`. Copy the three observed values to the text file in the order shown.

[Reference](https://kubernetes.io/docs/concepts/cluster-administration/networking/)

</details>
