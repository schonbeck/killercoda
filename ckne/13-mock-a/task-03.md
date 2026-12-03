Requests to `http://mockroute.lab.test/weather` should return `weather-ready` through Gateway `front`. Preserve the hostname and path.

**5 points**

<details>
<summary>Theory</summary>

A Gateway listener accepts traffic for a protocol and port. An HTTPRoute attaches to a listener and matches requests by properties such as hostname and path. The route's backend reference identifies where matching traffic goes.

</details>
