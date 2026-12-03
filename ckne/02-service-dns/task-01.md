Clients connect to `catalog:80`. Make that Service return `catalog-ready` again, with port 80 preserved.

<details>
<summary>Guidance and verification</summary>

Check the container port and the Service targetPort. Edit svc/catalog to target TCP 8080 and confirm from probe.

[Reference](https://kubernetes.io/docs/concepts/services-networking/service/)

</details>
