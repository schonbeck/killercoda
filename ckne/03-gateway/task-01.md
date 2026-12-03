Requests to `http://labroute.lab.test/weather` should return `weather-ready` through Gateway `front`. Preserve the hostname and path.

<details>
<summary>Guidance and verification</summary>

Inspect the route's `ResolvedRefs` condition and the Services. Set the backend name to `weather`, port 80. For a live check, forward `svc/front-istio` port 80 and supply the hostname in the HTTP Host header.

[Reference](https://gateway-api.sigs.k8s.io/guides/http-routing/)

</details>
