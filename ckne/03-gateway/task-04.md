Expose `dispatch` on TCP NodePort `31089` and verify that the node address returns `dispatch-ready`.

<details>
<summary>Guidance and verification</summary>

Edit `svc/dispatch` in `labnodeport`. Set `type: NodePort` and `nodePort: 31089` on the existing HTTP port. Curl a node's InternalIP from the terminal.

[Reference](https://kubernetes.io/docs/concepts/services-networking/service/#type-nodeport)

</details>
