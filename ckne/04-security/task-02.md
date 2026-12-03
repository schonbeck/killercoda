Pod `builder` may reach the `registry` workload on TCP 8080. Block its traffic to `sandbox` and keep `unrestricted` able to reach `sandbox`. The check uses Service IPs.

<details>
<summary>Theory</summary>

An egress NetworkPolicy restricts connections that selected Pods initiate. A policy can allow particular destinations and ports. DNS is a separate connection, so a client that resolves names may also need access to its DNS server.

</details>

<details>
<summary>Guidance and verification</summary>

Use an Egress NetworkPolicy selecting `app: builder`. Allow TCP 8080 to Pods labeled `app: registry`. A separate DNS rule would be required if clients used DNS names.

[Reference](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

</details>
