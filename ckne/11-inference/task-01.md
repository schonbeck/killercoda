Create `InferencePool/model-pool` selecting `app=model` on port 8000, with `Service/picker` as the endpoint-picker reference on port 9002. Route `/v1` traffic to the pool. The model and picker are CPU-only configuration fixtures. Validation covers the API wiring.

<details>
<summary>Theory</summary>

An InferencePool groups model-serving endpoints that can handle the same class of inference requests. An endpoint picker can choose a replica using signals such as queue depth or cache state, which helps distribute model requests more effectively.

</details>

<details>
<summary>Guidance and verification</summary>

Use `inference.networking.k8s.io/v1` for the pool and `targetPorts: [{number: 8000}]`. Set `endpointPickerRef` to `picker` on port 9002, and use an HTTPRoute backendRef with group `inference.networking.k8s.io`, kind `InferencePool`, and name `model-pool`.

[Reference](https://gateway-api-inference-extension.sigs.k8s.io/api-types/inferencepool/)

</details>
