A mirror Service operates at NodePort `31220` in both `k3d-west` and `k3d-east`. In the west context, publish both backends through the selectorless Service `global-mirror` so clients can use one DNS name. Node addresses are in `~/ckne/cluster-addresses.json`.

<details>
<summary>Theory</summary>

Kubernetes Service discovery is normally scoped to one cluster. Cross-cluster discovery needs a way to publish remote endpoints and a network path to reach them. A shared service name can then give clients access to backends in more than one cluster.

</details>

<details>
<summary>Guidance and verification</summary>

In `k3d-west`, create a manually managed EndpointSlice labeled `kubernetes.io/service-name: global-mirror`. Use both published node IPs and port `31220` named `http`. Check several requests from `probe`. Production multi-cluster discovery normally automates endpoint registration.

[Reference](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)

</details>
