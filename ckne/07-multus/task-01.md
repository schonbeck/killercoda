Create NetworkAttachmentDefinition `storage` in `labmultus` backed by a CNI bridge with host-local IPAM on `198.51.100.0/24`. Create BusyBox Pods `sender` and `receiver` with a container named `client` and attach both to `storage`. They must reach each other using `net1`.

<details>
<summary>Theory</summary>

Multus delegates to other CNI plugins so a Pod can have interfaces in addition to its primary cluster interface. A NetworkAttachmentDefinition describes an additional network. A Pod can request that network when it is created.

</details>

<details>
<summary>Guidance and verification</summary>

Create a `k8s.cni.cncf.io/v1` NetworkAttachmentDefinition with a JSON `spec.config` containing `cniVersion: 0.3.1`, `type: bridge`, `bridge: cknebr0`, and `ipam: {type: host-local, subnet: 198.51.100.0/24}`. Annotate the Pods with `k8s.v1.cni.cncf.io/networks: storage` before creating them.

[Reference](https://github.com/k8snetworkplumbingwg/multus-cni/blob/master/docs/quickstart.md)

</details>
