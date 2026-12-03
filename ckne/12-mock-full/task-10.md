Find the node running Pod `probe` in namespace `mockipam`, the Pod's IPv4 address, and the node's IPv4 Pod CIDR.

Save the answer in `~/ckne/mockipam.txt` as plain text with one value per line in the order shown. Replace each placeholder, including the angle brackets, with the value you found.

```text
<node-name>
<pod-ipv4-address>
<node-ipv4-pod-cidr>
```

**5 points**

<details>
<summary>Theory</summary>

IP address management (IPAM) assigns addresses to Pods. A Pod CIDR is a range reserved for Pod addresses. When IPAM allocates ranges per node, multiple Pods on a node can draw addresses from that node's range.

</details>
