Only Pod `reader` should reach the `records` app on TCP 8080. Pod `visitor` must be blocked and `reader` must still receive `records-ready`.

**6 points**

<details>
<summary>Theory</summary>

An ingress NetworkPolicy controls which connections can reach the Pods it selects. Rules can allow traffic from selected peers on specific ports. If multiple policies apply, their allowed traffic is combined.

</details>
