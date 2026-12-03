Restore two ready and available replicas behind `checkout`. Preserve the rollout and health checks. Both Pods must appear as ready endpoints.

<details>
<summary>Guidance and verification</summary>

Check readiness failures in Pod events and compare probe ports to container ports. Patch `/spec/template/spec/containers/0/readinessProbe/httpGet/port` to 8080. Inspect the EndpointSlice after the rollout.

[Reference](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)

</details>
