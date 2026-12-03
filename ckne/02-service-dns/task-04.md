Restore two ready and available replicas behind `checkout`. Preserve the rollout and health checks. Both Pods must appear as ready endpoints.

<details>
<summary>Theory</summary>

A readiness probe tells Kubernetes whether a container can serve traffic now. A container can be running while its Pod is unready. Services normally send traffic only to ready endpoints.

</details>

<details>
<summary>Guidance and verification</summary>

Check readiness failures in Pod events and compare probe ports to container ports. Patch `/spec/template/spec/containers/0/readinessProbe/httpGet/port` to 8080. Inspect the EndpointSlice after the rollout.

[Reference](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)

</details>
