Gateway `front` has no usable TLS secret. Use the existing cert-manager Issuer `lab-ca` to issue a certificate for `mocktls.lab.test` into `gateway-tls`. Verify HTTPS using the CA at `~/ckne/mocktls-ca.pem`.

**7 points**

<details>
<summary>Theory</summary>

With TLS termination, the Gateway presents a certificate and decrypts the incoming TLS connection. The client checks that it trusts the issuer and that the certificate covers the requested hostname. cert-manager can issue a certificate and store it with its private key in a Secret.

</details>
