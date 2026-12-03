Require strict mTLS in namespace `mockauth`. Only ServiceAccount `operator` may call app `reports`. The interposed proxy must return HTTP 403 to ServiceAccount `guest`.

**7 points**

<details>
<summary>Theory</summary>

Mutual TLS authenticates both peers and encrypts the connection. In Istio, a workload's identity is associated with its Kubernetes ServiceAccount. Authorization rules use that identity to decide which authenticated callers may reach a workload.

</details>
