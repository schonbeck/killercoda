Pod `builder` may reach the `registry` workload on TCP 8080. Block its traffic to `sandbox` and keep `unrestricted` able to reach `sandbox`. The check uses Service IPs.

<details>
<summary>Guidance and verification</summary>

Use an Egress NetworkPolicy selecting `app: builder`. Allow TCP 8080 to Pods labeled `app: registry`. A separate DNS rule would be required if clients used DNS names.

[Reference](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

</details>
