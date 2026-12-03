Restore two ready and available replicas behind `checkout`. Preserve the rollout and health checks. Both Pods must appear as ready endpoints.

**5 points**

<details>
<summary>Theory</summary>

A readiness probe tells Kubernetes whether a container can serve traffic now. A container can be running while its Pod is unready. Services normally send traffic only to ready endpoints.

</details>
