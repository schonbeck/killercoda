Expose `dispatch` on TCP NodePort `31089` and verify that the node address returns `dispatch-ready`.

<details>
<summary>Theory</summary>

A NodePort Service exposes a port on the cluster nodes and forwards incoming connections to Service backends. The node port is the entry point, while the application's listening port is on the backend.

</details>

<details>
<summary>Guidance and verification</summary>

Edit `svc/dispatch` in `labnodeport`. Set `type: NodePort` and `nodePort: 31089` on the existing HTTP port. Curl a node's InternalIP from the terminal.

[Reference](https://kubernetes.io/docs/concepts/services-networking/service/#type-nodeport)

</details>
