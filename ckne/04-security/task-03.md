Gateway `front` has no usable TLS secret. Use the existing cert-manager Issuer `lab-ca` to issue a certificate for `labtls.lab.test` into `gateway-tls`. Verify HTTPS using the CA at `~/ckne/labtls-ca.pem`.

<details>
<summary>Guidance and verification</summary>

Create a `cert-manager.io/v1` Certificate with `secretName: gateway-tls`, the DNS SAN `labtls.lab.test`, and `issuerRef: {name: lab-ca, kind: Issuer}`. Check readiness then forward port 443 from the Gateway Service and curl with the CA and SNI.

[Reference](https://cert-manager.io/docs/usage/certificate/)

</details>
