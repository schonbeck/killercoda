Only Pod `reader` should reach the `records` app on TCP 8080. Pod `visitor` must be blocked and `reader` must still receive `records-ready`.

<details>
<summary>Guidance and verification</summary>

Select destination Pods with `app: records`. Add an Ingress NetworkPolicy rule with a peer podSelector `app: reader` and port TCP 8080. Test both Pod identities.

[Reference](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

</details>
