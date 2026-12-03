From the existing Pod `probe`, make `http://stock-labcoredns.lab.test` return the same response as `http://inventory`. Configure CoreDNS centrally and preserve Service discovery.

<details>
<summary>Guidance and verification</summary>

Edit the `coredns` ConfigMap in `kube-system`. In the main server block add `rewrite stop { name exact stock-labcoredns.lab.test inventory.labcoredns.svc.cluster.local }` as a normal multiline Corefile block. Reload CoreDNS or restart its Deployment, then query the alias from the existing Pod.

[Reference](https://coredns.io/plugins/rewrite/)

</details>
