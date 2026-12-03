Pod `probe` cannot call `http://ledger`. Restore cluster-first DNS on the client and leave the ledger Service unchanged. Verify the response is `ledger-ready`.

**5 points**

<details>
<summary>Theory</summary>

Kubernetes DNS gives Services names that Pods can resolve. A Pod's DNS policy controls its resolver and search domains. A short Service name usually works within the same namespace because the resolver appends that namespace's search suffix.

</details>
