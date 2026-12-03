Clients connect to `catalog:80`. Make that Service return `catalog-ready` again, with port 80 preserved.

**5 points**

<details>
<summary>Theory</summary>

A Service gives clients a stable address for a set of backends. Its port is where clients connect, and its target port is where the backend application listens. Those ports can have different numbers.

</details>
