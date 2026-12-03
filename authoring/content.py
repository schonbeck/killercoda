"""Public CKNE objectives mapped to original tasks and guided solutions."""
from dataclasses import dataclass, field

@dataclass(frozen=True)
class Task:
    title: str
    domain: str
    points: int
    prompt: str
    guide: str
    reference: str
    mock: str = ""
    answer_lines: tuple[str, ...] = ()
    theory: str = field(kw_only=True)

CNI = "Core infrastructure and CNI"
SERVICE = "Service networking and DNS"
TRAFFIC = "Advanced traffic management"
SECURITY = "Network security and policy"
OBSERVE = "Observability"

K8S = "https://kubernetes.io/docs/"
GATEWAY = "https://gateway-api.sigs.k8s.io/guides/"
CILIUM = "https://docs.cilium.io/en/stable/"
ISTIO = "https://istio.io/latest/docs/"

TASKS = {
    "ipam": Task("Trace a Pod IP to its allocation", CNI, 5,
        "Find the node running Pod `probe` in namespace `{ns}`, the Pod's IPv4 address, and the node's IPv4 Pod CIDR.",
        "Find the Pod with `kubectl -n {ns} get pod probe -o wide`. Read the assigned node's `spec.podCIDR`. If Cilium owns allocation, inspect the matching `CiliumNode.spec.ipam.podCIDRs`. Copy the three observed values to the text file in the order shown.",
        K8S + "concepts/cluster-administration/networking/",
        answer_lines=("node-name", "pod-ipv4-address", "node-ipv4-pod-cidr"),
        theory=(
                "IP address management (IPAM) assigns addresses to Pods. A Pod CIDR is a range reserved for Pod "
                "addresses. When IPAM allocates ranges per node, multiple Pods on a node can draw addresses "
                "from that node's range.")),
    "packet": Task("Recover a broken packet path", CNI, 5,
        "The Linux namespace `{ns}a` cannot ping `192.0.2.2` in `{ns}b`. Restore ICMP with the existing interfaces and addresses. Save the plain-text output from `tcpdump` to `~/ckne/{ns}.txt`. The output must show at least one ICMP echo request and one ICMP echo reply.",
        "Check each side with `ip -n {ns}b address`. Compare traffic on the wire and the receive chain. Run `ip netns exec {ns}b iptables -L INPUT -n -v`; remove the matching ICMP DROP rule. Start `ip netns exec {ns}b timeout 10 tcpdump -ni right -c 2 icmp > ~/ckne/{ns}.txt &`, then ping from `{ns}a` after the capture starts.",
        "https://www.tcpdump.org/manpages/tcpdump.1.html",
        theory=(
                "A Linux network namespace has its own interfaces, routes, and firewall rules. A virtual "
                "Ethernet pair connects two interfaces so packets sent through one arrive at the other. An ICMP "
                "ping needs an echo request and a return reply.")),
    "dns": Task("Repair Pod DNS", CNI, 5,
        "Pod `probe` cannot call `http://ledger`. Restore cluster-first DNS on the client and leave the ledger Service unchanged. Verify the response is `ledger-ready`.",
        "Inspect `kubectl -n {ns} get pod probe -o yaml` and its resolv.conf. Recreate it as a BusyBox Pod with ordinary ClusterFirst DNS and a long-running command. Keep the name and container name `client`.",
        K8S + "concepts/services-networking/dns-pod-service/",
        theory=(
                "Kubernetes DNS gives Services names that Pods can resolve. A Pod's DNS policy controls its "
                "resolver and search domains. A short Service name usually works within the same namespace "
                "because the resolver appends that namespace's search suffix.")),
    "service": Task("Restore a Service's backend port", SERVICE, 5,
        "Clients connect to `catalog:80`. Make that Service return `catalog-ready` again, with port 80 preserved.",
        "Check the container port and the Service targetPort. Edit svc/catalog to target TCP 8080 and confirm from probe.",
        K8S + "concepts/services-networking/service/",
        theory=(
                "A Service gives clients a stable address for a set of backends. Its port is where clients "
                "connect, and its target port is where the backend application listens. Those ports can have "
                "different numbers.")),
    "endpoints": Task("Publish a manually managed backend", SERVICE, 5,
        "Make the selectorless Service `archive` return `archive-ready` from the existing `archive` Pod. Keep the Service selectorless and use EndpointSlice.",
        "Get the archive Pod IP. Create a `discovery.k8s.io/v1` EndpointSlice with label `kubernetes.io/service-name: archive`, `addressType: IPv4`, `ports: [{name: http, protocol: TCP, port: 8080}]`, and that IP under `endpoints[].addresses`.",
        K8S + "concepts/services-networking/service/#services-without-selectors",
        theory=(
                "EndpointSlices hold the backend addresses and ports for a Service. Kubernetes normally derives "
                "them from the Pods that match the Service selector. A selectorless Service can use manually "
                "managed EndpointSlices to reach backends.")),
    "coredns": Task("Add a CoreDNS alias", SERVICE, 5,
        "From the existing Pod `probe`, make `http://stock-{ns}.lab.test` return the same response as `http://inventory`. Configure CoreDNS centrally and preserve Service discovery.",
        "Edit the `coredns` ConfigMap in `kube-system`. In the main server block add `rewrite stop { name exact stock-{ns}.lab.test inventory.{ns}.svc.cluster.local }` as a normal multiline Corefile block. Reload CoreDNS or restart its Deployment, then query the alias from the existing Pod.",
        "https://coredns.io/plugins/rewrite/",
        theory=(
                "CoreDNS processes DNS queries through plugins configured in its Corefile. A DNS rewrite can "
                "map an alias to a Service name that CoreDNS already knows. The answer still needs to match "
                "what the client expects for the original query.")),
    "ready": Task("Recover a rollout's endpoints", SERVICE, 5,
        "Restore two ready and available replicas behind `checkout`. Preserve the rollout and health checks. Both Pods must appear as ready endpoints.",
        "Check readiness failures in Pod events and compare probe ports to container ports. Patch `/spec/template/spec/containers/0/readinessProbe/httpGet/port` to 8080. Inspect the EndpointSlice after the rollout.",
        K8S + "concepts/configuration/liveness-readiness-startup-probes/",
        theory=(
                "A readiness probe tells Kubernetes whether a container can serve traffic now. A container can "
                "be running while its Pod is unready. Services normally send traffic only to ready endpoints.")),
    "nodeport": Task("Expose a workload at a fixed port", TRAFFIC, 5,
        "Expose `dispatch` on TCP NodePort `31089` and verify that the node address returns `dispatch-ready`.",
        "Edit `svc/dispatch` in `{ns}`. Set `type: NodePort` and `nodePort: 31089` on the existing HTTP port. Curl a node's InternalIP from the terminal.",
        K8S + "concepts/services-networking/service/#type-nodeport",
        theory=(
                "A NodePort Service exposes a port on the cluster nodes and forwards incoming connections to "
                "Service backends. The node port is the entry point, while the application's listening port is "
                "on the backend.")),
    "route": Task("Repair an HTTPRoute", SERVICE, 5,
        "Requests to `http://{ns}.lab.test/weather` should return `weather-ready` through Gateway `front`. Preserve the hostname and path.",
        "Inspect the route's `ResolvedRefs` condition and the Services. Set the backend name to `weather`, port 80. For a live check, forward `svc/front-istio` port 80 and supply the hostname in the HTTP Host header.",
        GATEWAY + "http-routing/",
        theory=(
                "A Gateway listener accepts traffic for a protocol and port. An HTTPRoute attaches to a "
                "listener and matches requests by properties such as hostname and path. The route's backend "
                "reference identifies where matching traffic goes.")),
    "weights": Task("Shift traffic to a canary", TRAFFIC, 8,
        "Gateway `front` serves two releases. Route 75% of traffic to `stable` and 25% to `canary`. Keep both backends and the existing hostname.",
        "Edit the two `backendRefs` and set their weights to 75 and 25. Check route status and probe the listener with the proper Host header.",
        GATEWAY + "traffic-splitting/",
        "The rollout owner wants 80% of traffic to `stable` and 20% to `canary` on Gateway `front`. Preserve the current hostname and listener.",
        theory=(
                "When an HTTPRoute rule has multiple backends, weights describe each backend's share of "
                "matching traffic. The shares are relative to the sum of all weights in the rule. Canary "
                "releases use this to expose a new version to a fraction of requests.")),
    "l7": Task("Move an application to a new route", TRAFFIC, 7,
        "At the existing hostname, serve `runbook` from `/reference` on Gateway `front`. Retire `/old`.",
        "Edit `httproute/front` and replace the old `PathPrefix`. Keep the `manual:80` backend and check the new path using the matching hostname.",
        GATEWAY + "http-routing/",
        theory=(
                "Layer 7 routing uses information from the HTTP request, such as the hostname and path. An "
                "exact match applies to a single path. A path prefix can also match subordinate paths, so the "
                "choice affects which requests reach the backend.")),
    "isolation": Task("Limit ingress to an approved client", SECURITY, 6,
        "Only Pod `reader` should reach the `records` app on TCP 8080. Pod `visitor` must be blocked and `reader` must still receive `records-ready`.",
        "Select destination Pods with `app: records`. Add an Ingress NetworkPolicy rule with a peer podSelector `app: reader` and port TCP 8080. Test both Pod identities.",
        K8S + "concepts/services-networking/network-policies/",
        theory=(
                "An ingress NetworkPolicy controls which connections can reach the Pods it selects. Rules can "
                "allow traffic from selected peers on specific ports. If multiple policies apply, their allowed "
                "traffic is combined.")),
    "tls": Task("Issue and verify a Gateway certificate", SECURITY, 7,
        "Gateway `front` has no usable TLS secret. Use the existing cert-manager Issuer `lab-ca` to issue a certificate for `{ns}.lab.test` into `gateway-tls`. Verify HTTPS using the CA at `~/ckne/{ns}-ca.pem`.",
        "Create a `cert-manager.io/v1` Certificate with `secretName: gateway-tls`, the DNS SAN `{ns}.lab.test`, and `issuerRef: {name: lab-ca, kind: Issuer}`. Check readiness then forward port 443 from the Gateway Service and curl with the CA and SNI.",
        "https://cert-manager.io/docs/usage/certificate/",
        theory=(
                "With TLS termination, the Gateway presents a certificate and decrypts the incoming TLS "
                "connection. The client checks that it trusts the issuer and that the certificate covers the "
                "requested hostname. cert-manager can issue a certificate and store it with its private key in "
                "a Secret.")),
    "auth": Task("Use mesh identity to authorize requests", SECURITY, 7,
        "Require strict mTLS in namespace `{ns}`. Only ServiceAccount `operator` may call app `reports`. The interposed proxy must return HTTP 403 to ServiceAccount `guest`.",
        "Use namespace-wide Istio `PeerAuthentication` with `mtls.mode: STRICT`. Add an `AuthorizationPolicy` selecting `app: reports` and allow only principal `cluster.local/ns/{ns}/sa/operator`. Test both identities.",
        ISTIO + "tasks/security/authorization/authz-http/",
        theory=(
                "Mutual TLS authenticates both peers and encrypts the connection. In Istio, a workload's "
                "identity is associated with its Kubernetes ServiceAccount. Authorization rules use that "
                "identity to decide which authenticated callers may reach a workload.")),
    "egress_policy": Task("Restrict outbound traffic", SECURITY, 5,
        "Pod `builder` may reach the `registry` workload on TCP 8080. Block its traffic to `sandbox` and keep `unrestricted` able to reach `sandbox`. The check uses Service IPs.",
        "Use an Egress NetworkPolicy selecting `app: builder`. Allow TCP 8080 to Pods labeled `app: registry`. A separate DNS rule would be required if clients used DNS names.",
        K8S + "concepts/services-networking/network-policies/",
        theory=(
                "An egress NetworkPolicy restricts connections that selected Pods initiate. A policy can allow "
                "particular destinations and ports. DNS is a separate connection, so a client that resolves "
                "names may also need access to its DNS server.")),
    "metrics": Task("Identify the slow backend in Prometheus", OBSERVE, 5,
        "Query live Prometheus in namespace `{ns}`. Find the maximum value of `edge_request_duration_seconds` and its `backend` label.",
        "From the host, forward port 9090 of `svc/prometheus`. Query the Prometheus UI or API with `topk(1, edge_request_duration_seconds)` and record the label and sample value.",
        "https://prometheus.io/docs/prometheus/latest/querying/basics/",
        answer_lines=("backend-label-value", "duration-in-seconds-as-a-number"),
        theory=(
                "Prometheus represents each unique set of metric labels as a separate time series. An instant "
                "query compares values at one evaluation time. Labels identify the backend or other dimension "
                "associated with each value.")),
    "trace": Task("Find the slowest downstream span", OBSERVE, 5,
        "In Jaeger in namespace `{ns}`, inspect trace ID `5a99ee08123456a1`. Find the longest non-root span.",
        "Forward port 16686 of `svc/jaeger` and open the trace or get `/api/traces/5a99ee08123456a1`. Compare child spans only. The Jaeger API reports span durations in microseconds.",
        "https://www.jaegertracing.io/docs/1.76/apis/",
        answer_lines=("service-name", "operation-name", "duration-in-microseconds-as-an-integer"),
        theory=(
                "A trace groups the operations that handled one request. A span records one operation and its "
                "duration, and a parent relationship shows where the span fits in the request. The root span "
                "often covers the entire request, including time spent in child spans.")),
    "logs": Task("Audit the failing request", OBSERVE, 5,
        "Find the edge proxy log entry for request `r888` in namespace `{ns}`.",
        "Inspect `kubectl -n {ns} logs proxy`. Filter on the request ID before copying the status and detail to the answer file.",
        K8S + "concepts/cluster-administration/logging/",
        answer_lines=("request-id", "http-status-code-as-an-integer", "detail-value"),
        theory=(
                "An access log records what a proxy observed while handling a request. A request ID can connect "
                "related log entries, the status code records the HTTP outcome, and a detail field can explain "
                "how the proxy reached that outcome.")),
    "cni": Task("Install Cilium without kube-proxy", CNI, 0,
        "A new lab cluster has no CNI and kube-proxy is absent. Install Cilium so Pod `probe` can resolve and call `http://relay`. Configure Kubernetes IPAM and kube-proxy replacement. The direct API address is in `~/ckne/api-address`.",
        "Use the Cilium 1.20.5 OCI chart in `kube-system`. Set `k8sServiceHost` from the file, `k8sServicePort=6443`, `kubeProxyReplacement=true`, `ipam.mode=kubernetes` and `operator.replicas=1`. Check the agent and CoreDNS before testing the Service.",
        CILIUM + "network/kubernetes/kubeproxy-free/",
        theory=(
                "A CNI plugin connects Pods to the network. Kubernetes Services also need a data plane that "
                "forwards connections from the Service address to backend Pods. Cilium can handle both jobs, "
                "including Service forwarding without kube-proxy.")),
    "multus": Task("Attach a secondary Pod network", CNI, 0,
        "Create NetworkAttachmentDefinition `storage` in `{ns}` backed by a CNI bridge with host-local IPAM on `198.51.100.0/24`. Create BusyBox Pods `sender` and `receiver` with a container named `client` and attach both to `storage`. They must reach each other using `net1`.",
        "Create a `k8s.cni.cncf.io/v1` NetworkAttachmentDefinition with a JSON `spec.config` containing `cniVersion: 0.3.1`, `type: bridge`, `bridge: cknebr0`, and `ipam: {type: host-local, subnet: 198.51.100.0/24}`. Annotate the Pods with `k8s.v1.cni.cncf.io/networks: storage` before creating them.",
        "https://github.com/k8snetworkplumbingwg/multus-cni/blob/master/docs/quickstart.md",
        theory=(
                "Multus delegates to other CNI plugins so a Pod can have interfaces in addition to its primary "
                "cluster interface. A NetworkAttachmentDefinition describes an additional network. A Pod can "
                "request that network when it is created.")),
    "mesh": Task("Discover and balance across two clusters", TRAFFIC, 0,
        "A mirror Service operates at NodePort `31220` in both `k3d-west` and `k3d-east`. In the west context, publish both backends through the selectorless Service `global-mirror` so clients can use one DNS name. Node addresses are in `~/ckne/cluster-addresses.json`.",
        "In `k3d-west`, create a manually managed EndpointSlice labeled `kubernetes.io/service-name: global-mirror`. Use both published node IPs and port `31220` named `http`. Check several requests from `probe`. Production multi-cluster discovery normally automates endpoint registration.",
        K8S + "concepts/services-networking/endpoint-slices/",
        theory=(
                "Kubernetes Service discovery is normally scoped to one cluster. Cross-cluster discovery needs "
                "a way to publish remote endpoints and a network path to reach them. A shared service name can "
                "then give clients access to backends in more than one cluster.")),
    "egress": Task("Route traffic through a Cilium egress node", TRAFFIC, 0,
        "Make outbound requests from Pod `sender` to the lab HTTP destination leave via the node labeled `role=egress`. Get the destination and expected source addresses from `~/ckne/egress-addresses.json`.",
        "Use a cluster-wide `CiliumEgressGatewayPolicy`. Match the sender's Pod label and namespace, specify the destination as a /32, and select the egress node by `role: egress` using device `eth0`. The lab HTTP server returns the source IP it observed.",
        CILIUM + "network/egress-gateway/egress-gateway/",
        theory=(
                "A Cilium egress gateway sends traffic from selected Pods to matching external destinations "
                "through a chosen node. Source NAT gives that traffic a predictable source address. External "
                "systems can use that address for firewall rules or allowlists.")),
    "wireguard": Task("Enable Cilium WireGuard encryption", SECURITY, 0,
        "Enable Cilium WireGuard for Pods and node-level traffic in this two-node cluster. Both agents should report an encryption peer, and Pod `primary` must still reach Pod `secondary`.",
        "Upgrade Cilium with the same chart version and existing configuration. Set `encryption.enabled=true`, `encryption.type=wireguard`, and `encryption.nodeEncryption=true`. Inspect the agent's `cilium-dbg encrypt status` on each node.",
        CILIUM + "security/network/encryption-wireguard/",
        theory=(
                "WireGuard creates encrypted tunnels between peers. Cilium can use those tunnels to protect "
                "traffic between Pods on different nodes. An additional node-encryption setting extends "
                "protection to eligible host-network traffic.")),
    "inference": Task("Configure an inference-aware backend", TRAFFIC, 0,
        "Create `InferencePool/model-pool` selecting `app=model` on port 8000, with `Service/picker` as the endpoint-picker reference on port 9002. Route `/v1` traffic to the pool. The model and picker are CPU-only configuration fixtures. Validation covers the API wiring.",
        "Use `inference.networking.k8s.io/v1` for the pool and `targetPorts: [{number: 8000}]`. Set `endpointPickerRef` to `picker` on port 9002, and use an HTTPRoute backendRef with group `inference.networking.k8s.io`, kind `InferencePool`, and name `model-pool`.",
        "https://gateway-api-inference-extension.sigs.k8s.io/api-types/inferencepool/",
        theory=(
                "An InferencePool groups model-serving endpoints that can handle the same class of inference "
                "requests. An endpoint picker can choose a replica using signals such as queue depth or cache "
                "state, which helps distribute model requests more effectively.")),
}

# IDs are ordered as they appear on the learner page. Mock sections deliberately interleave domains.
MOCK_A = ("service", "packet", "route", "metrics", "isolation", "endpoints", "weights", "dns", "trace")
MOCK_B = ("ipam", "nodeport", "auth", "logs", "ready", "tls", "coredns", "egress_policy", "l7")

SCENARIOS = (
    ("01-core", "Core infrastructure and CNI", "Diagnose Pod IP allocation, packet flow, and DNS.", "k3s", ("ipam", "packet", "dns"), 30, False),
    ("02-service-dns", "Service networking and DNS", "Repair Services, EndpointSlices, CoreDNS, and a rollout.", "kubeadm", ("service", "endpoints", "coredns", "ready"), 35, False),
    ("03-gateway", "Gateway API and traffic management", "Repair routes, change weights, and expose an application.", "istio", ("route", "weights", "l7", "nodeport"), 35, False),
    ("04-security", "Network policy, TLS, and mesh identity", "Enforce ingress, egress, TLS, and workload identity.", "k3s-istio", ("isolation", "egress_policy", "tls", "auth"), 40, False),
    ("05-observability", "Metrics, traces, and logs", "Triage a slow backend and collect evidence.", "kubeadm", ("metrics", "trace", "logs"), 25, False),
    ("06-cilium", "Install Cilium and replace kube-proxy", "Bootstrap networking on a fresh cluster.", "linux", ("cni",), 25, False),
    ("07-multus", "Multus and secondary interfaces", "Attach and test a second Pod network.", "kubeadm", ("multus",), 25, False),
    ("08-cross-cluster", "Cross-cluster service discovery", "Send traffic through one Service to two Kubernetes clusters.", "linux", ("mesh",), 25, False),
    ("09-egress-gateway", "Cilium egress gateway", "Route a selected Pod's egress through a dedicated node.", "linux", ("egress",), 25, False),
    ("10-wireguard", "Cilium WireGuard", "Enable encryption and check two-node connectivity.", "linux", ("wireguard",), 25, False),
    ("11-inference", "Gateway API inference routing", "Wire an InferencePool into an HTTPRoute using CPU-only fixtures.", "istio", ("inference",), 25, False),
    ("12-mock-full", "CKNE practice exam · 120 minutes", "18 original tasks and 100 points across all five domains.", "k3s-istio", MOCK_A + MOCK_B, 120, True),
    ("13-mock-a", "CKNE practice exam · Section A", "Nine tasks for a one-hour Killercoda session.", "k3s-istio", MOCK_A, 45, True),
    ("14-mock-b", "CKNE practice exam · Section B", "Nine more tasks for a one-hour Killercoda session.", "k3s-istio", MOCK_B, 45, True),
)
