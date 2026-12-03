Make the selectorless Service `archive` return `archive-ready` from the existing `archive` Pod. Keep the Service selectorless and use EndpointSlice.

**5 points**

<details>
<summary>Theory</summary>

EndpointSlices hold the backend addresses and ports for a Service. Kubernetes normally derives them from the Pods that match the Service selector. A selectorless Service can use manually managed EndpointSlices to reach backends.

</details>
