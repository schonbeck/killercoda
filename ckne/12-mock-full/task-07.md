The rollout owner wants 80% of traffic to `stable` and 20% to `canary` on Gateway `front`. Preserve the current hostname and listener.

**8 points**

<details>
<summary>Theory</summary>

When an HTTPRoute rule has multiple backends, weights describe each backend's share of matching traffic. The shares are relative to the sum of all weights in the rule. Canary releases use this to expose a new version to a fraction of requests.

</details>
