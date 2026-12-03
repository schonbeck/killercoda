At the existing hostname, serve `runbook` from `/reference` on Gateway `front`. Retire `/old`.

<details>
<summary>Theory</summary>

Layer 7 routing uses information from the HTTP request, such as the hostname and path. An exact match applies to a single path. A path prefix can also match subordinate paths, so the choice affects which requests reach the backend.

</details>

<details>
<summary>Guidance and verification</summary>

Edit `httproute/front` and replace the old `PathPrefix`. Keep the `manual:80` backend and check the new path using the matching hostname.

[Reference](https://gateway-api.sigs.k8s.io/guides/http-routing/)

</details>
