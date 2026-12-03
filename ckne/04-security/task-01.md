Only Pod `reader` should reach the `records` app on TCP 8080. Pod `visitor` must be blocked and `reader` must still receive `records-ready`.

<details>
<summary>Theory</summary>

An ingress NetworkPolicy controls which connections can reach the Pods it selects. Rules can allow traffic from selected peers on specific ports. If multiple policies apply, their allowed traffic is combined.

</details>

<details>
<summary>Guidance and verification</summary>

Select destination Pods with `app: records`. Add an Ingress NetworkPolicy rule with a peer podSelector `app: reader` and port TCP 8080. Test both Pod identities.

[Reference](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

</details>
