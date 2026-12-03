At the existing hostname, serve `runbook` from `/reference` on Gateway `front`. Retire `/old`.

<details>
<summary>Guidance and verification</summary>

Edit `httproute/front` and replace the old `PathPrefix`. Keep the `manual:80` backend and check the new path using the matching hostname.

[Reference](https://gateway-api.sigs.k8s.io/guides/http-routing/)

</details>
