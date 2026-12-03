At the existing hostname, serve `runbook` from `/reference` on Gateway `front`. Retire `/old`.

**7 points**

<details>
<summary>Theory</summary>

Layer 7 routing uses information from the HTTP request, such as the hostname and path. An exact match applies to a single path. A path prefix can also match subordinate paths, so the choice affects which requests reach the backend.

</details>
