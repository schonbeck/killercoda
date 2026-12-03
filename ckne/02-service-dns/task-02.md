Make the selectorless Service `archive` return `archive-ready` from the existing `archive` Pod. Keep the Service selectorless and use EndpointSlice.

<details>
<summary>Theory</summary>

EndpointSlices hold the backend addresses and ports for a Service. Kubernetes normally derives them from the Pods that match the Service selector. A selectorless Service can use manually managed EndpointSlices to reach backends.

</details>

<details>
<summary>Guidance and verification</summary>

Get the archive Pod IP. Create a `discovery.k8s.io/v1` EndpointSlice with label `kubernetes.io/service-name: archive`, `addressType: IPv4`, `ports: [{name: http, protocol: TCP, port: 8080}]`, and that IP under `endpoints[].addresses`.

[Reference](https://kubernetes.io/docs/concepts/services-networking/service/#services-without-selectors)

</details>
