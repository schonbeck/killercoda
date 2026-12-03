Gateway `front` serves two releases. Route 75% of traffic to `stable` and 25% to `canary`. Keep both backends and the existing hostname.

<details>
<summary>Guidance and verification</summary>

Edit the two `backendRefs` and set their weights to 75 and 25. Check route status and probe the listener with the proper Host header.

[Reference](https://gateway-api.sigs.k8s.io/guides/traffic-splitting/)

</details>
