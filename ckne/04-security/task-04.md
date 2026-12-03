Require strict mTLS in namespace `labauth`. Only ServiceAccount `operator` may call app `reports`. The interposed proxy must return HTTP 403 to ServiceAccount `guest`.

<details>
<summary>Guidance and verification</summary>

Use namespace-wide Istio `PeerAuthentication` with `mtls.mode: STRICT`. Add an `AuthorizationPolicy` selecting `app: reports` and allow only principal `cluster.local/ns/labauth/sa/operator`. Test both identities.

[Reference](https://istio.io/latest/docs/tasks/security/authorization/authz-http/)

</details>
