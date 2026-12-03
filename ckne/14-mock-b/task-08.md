Pod `builder` may reach the `registry` workload on TCP 8080. Block its traffic to `sandbox` and keep `unrestricted` able to reach `sandbox`. The check uses Service IPs.

**5 points**

<details>
<summary>Theory</summary>

An egress NetworkPolicy restricts connections that selected Pods initiate. A policy can allow particular destinations and ports. DNS is a separate connection, so a client that resolves names may also need access to its DNS server.

</details>
