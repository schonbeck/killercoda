Requests to `http://labroute.lab.test/weather` should return `weather-ready` through Gateway `front`. Preserve the hostname and path.

<details>
<summary>Theory</summary>

A Gateway listener accepts traffic for a protocol and port. An HTTPRoute attaches to a listener and matches requests by properties such as hostname and path. The route's backend reference identifies where matching traffic goes.

</details>

<details>
<summary>Guidance and verification</summary>

Inspect the route's `ResolvedRefs` condition and the Services. Set the backend name to `weather`, port 80. For a live check, forward `svc/front-istio` port 80 and supply the hostname in the HTTP Host header.

[Reference](https://gateway-api.sigs.k8s.io/guides/http-routing/)

</details>
