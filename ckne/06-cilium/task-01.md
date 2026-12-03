A new lab cluster has no CNI and kube-proxy is absent. Install Cilium so Pod `probe` can resolve and call `http://relay`. Configure Kubernetes IPAM and kube-proxy replacement. The direct API address is in `~/ckne/api-address`.

<details>
<summary>Theory</summary>

A CNI plugin connects Pods to the network. Kubernetes Services also need a data plane that forwards connections from the Service address to backend Pods. Cilium can handle both jobs, including Service forwarding without kube-proxy.

</details>

<details>
<summary>Guidance and verification</summary>

Use the Cilium 1.20.5 OCI chart in `kube-system`. Set `k8sServiceHost` from the file, `k8sServicePort=6443`, `kubeProxyReplacement=true`, `ipam.mode=kubernetes` and `operator.replicas=1`. Check the agent and CoreDNS before testing the Service.

[Reference](https://docs.cilium.io/en/stable/network/kubernetes/kubeproxy-free/)

</details>
