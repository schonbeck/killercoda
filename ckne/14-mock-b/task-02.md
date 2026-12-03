Expose `dispatch` on TCP NodePort `31089` and verify that the node address returns `dispatch-ready`.

**5 points**

<details>
<summary>Theory</summary>

A NodePort Service exposes a port on the cluster nodes and forwards incoming connections to Service backends. The node port is the entry point, while the application's listening port is on the backend.

</details>
