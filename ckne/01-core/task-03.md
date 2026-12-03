Pod `probe` cannot call `http://ledger`. Restore cluster-first DNS on the client and leave the ledger Service unchanged. Verify the response is `ledger-ready`.

<details>
<summary>Theory</summary>

Kubernetes DNS gives Services names that Pods can resolve. A Pod's DNS policy controls its resolver and search domains. A short Service name usually works within the same namespace because the resolver appends that namespace's search suffix.

</details>

<details>
<summary>Guidance and verification</summary>

Inspect `kubectl -n labdns get pod probe -o yaml` and its resolv.conf. Recreate it as a BusyBox Pod with ordinary ClusterFirst DNS and a long-running command. Keep the name and container name `client`.

[Reference](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)

</details>
