K3S_IMAGE = "rancher/k3s:v1.37.2-k3s1"
K3D_VERSION = "v5.9.0"
CILIUM_VERSION = "1.20.5"

def bootstrap_cluster(name="ckne", *, cilium=False, agents=0, network=None, cidr="10.42.0.0/16",
                      service_cidr="10.43.0.0/16"):
    setup_stage("Preparing kubectl and k3d")
    with ThreadPoolExecutor(max_workers=2) as downloads:
        kubectl = downloads.submit(install_binary, "kubectl", "https://dl.k8s.io/release/v1.37.2/bin/linux/amd64/kubectl")
        k3d = downloads.submit(install_binary, "k3d",
                               f"https://github.com/k3d-io/k3d/releases/download/{K3D_VERSION}/k3d-linux-amd64")
        kubectl.result()
        binary = k3d.result()
    for cli in ("kubectl", "k3d"):
        executable = Path("/usr/local/bin") / cli
        if not executable.exists() and not executable.is_symlink():
            executable.symlink_to(STATE / "bin" / cli)
    flags = ["--disable=traefik,servicelb,metrics-server,local-storage@server:*",
             f"--cluster-cidr={cidr}@server:*", f"--service-cidr={service_cidr}@server:*"]
    if cilium:
        flags += ["--flannel-backend=none@server:*", "--disable-kube-proxy@server:*",
                  "--disable-network-policy@server:*"]
    options = [opt for flag in flags for opt in ("--k3s-arg", flag)]
    if network:
        options += ["--network", network]
    if cilium:
        options += ["--wait=false"]
    setup_stage(f"Starting K3s cluster '{name}' (may download container images)")
    command(binary, "cluster", "create", name, "--image", K3S_IMAGE, "--agents", str(agents),
            "--timeout", "180s", *options, timeout=220)
    setup_stage(f"Waiting for the Kubernetes API in '{name}'")
    poll(lambda: k("get", "--raw", "/readyz", context=f"k3d-{name}"), 60)

def node_container_ip(name):
    addresses = json.loads(command("docker", "inspect", "--format", "{{json .NetworkSettings.Networks}}", name))
    return next(net["IPAddress"] for net in addresses.values() if net["IPAddress"])

def cilium_install(*flags):
    setup_stage("Installing Cilium and waiting for its nodes")
    endpoint = node_container_ip("k3d-ckne-server-0")
    helm("upgrade", "--install", "cilium", "oci://quay.io/cilium/charts/cilium",
         "--version", CILIUM_VERSION, "-n", "kube-system",
         "--set", f"k8sServiceHost={endpoint}", "--set", "k8sServicePort=6443",
         "--set", "kubeProxyReplacement=true", "--set", "ipam.mode=kubernetes",
         "--set", "operator.replicas=1", "--wait", "--timeout", "180s", *flags)
    k("wait", "--for=condition=Ready", "node", "--all", "--timeout=80s", timeout=85)

def setup_cni(ns):
    bootstrap_cluster(cilium=True)
    (WORK / "api-address").write_text(node_container_ip("k3d-ckne-server-0") + "\n")
    install_binary("helm", f"https://get.helm.sh/helm-{HELM_VERSION}-linux-amd64.tar.gz", "linux-amd64/helm")
    if not os.path.exists("/usr/local/bin/helm"):
        Path("/usr/local/bin/helm").symlink_to(STATE / "bin" / "helm")
    namespace(ns)
    web(ns, "relay", "relay-ready")
    svc(ns, "relay", selector="relay")
    probe(ns)

def check_cni(ns):
    assert get("configmap", "cilium-config", "kube-system")["data"]["kube-proxy-replacement"] == "true"
    assert wget(ns, "http://relay") == "relay-ready", "Check Cilium, CoreDNS, and service routing."

def setup_multus(ns):
    namespace(ns)
    manifest = command("curl", "-fsSL", "--retry", "2",
                       "https://raw.githubusercontent.com/k8snetworkplumbingwg/multus-cni/v4.2.3/deployments/multus-daemonset.yml",
                       timeout=50)
    manifest = manifest.replace("multus-cni:snapshot", "multus-cni:v4.2.3")
    k("apply", "-f", "-", data=manifest, timeout=45)
    k("rollout", "status", "ds/kube-multus-ds", "-n", "kube-system", "--timeout=90s", timeout=95)
    assert Path("/opt/cni/bin/bridge").exists() and Path("/opt/cni/bin/host-local").exists(), "Host CNI plugins are missing."

def check_multus(ns):
    for name in ("sender", "receiver"):
        assert run(ns, "ip", "-4", "addr", "show", "dev", "net1", pod=name)
    peer = re.search(r"inet (198\.51\.100\.\d+)/", run(ns, "ip", "-4", "addr", "show", "dev", "net1", pod="receiver"))
    assert peer, "Allocate addresses on the secondary subnet."
    run(ns, "ping", "-I", "net1", "-W", "2", "-c", "1", peer[1], pod="sender")

def setup_mesh(ns):
    command("docker", "network", "create", "ckne-interconnect")
    bootstrap_cluster("west", network="ckne-interconnect")
    bootstrap_cluster("east", network="ckne-interconnect", cidr="10.52.0.0/16", service_cidr="10.53.0.0/16")
    for site in ("west", "east"):
        ctx = f"k3d-{site}"
        apply(obj("v1", "Namespace", ns), context=ctx)
        web(ns, "mirror", site, context=ctx)
        svc(ns, "mirror", selector="mirror", node_port=31220, context=ctx)
        ready(ns, context=ctx)
    probe(ns, context="k3d-west")
    svc(ns, "global-mirror", target=31220, context="k3d-west")
    ready(ns, context="k3d-west")
    addresses = {site: node_container_ip(f"k3d-{site}-server-0") for site in ("west", "east")}
    (WORK / "cluster-addresses.json").write_text(json.dumps(addresses, indent=2))

def check_mesh(ns):
    assert not get("svc", "global-mirror", ns, "k3d-west")["spec"].get("selector")
    responses = {wget(ns, "http://global-mirror", context="k3d-west") for _ in range(24)}
    assert responses == {"east", "west"}, "Both clusters should serve requests through the same Service DNS name."

def setup_egress(ns):
    bootstrap_cluster(cilium=True, agents=1)
    cilium_install("--set", "egressGateway.enabled=true", "--set", "bpf.masquerade=true")
    namespace(ns)
    k("label", "node", "k3d-ckne-agent-0", "role=egress")
    endpoint = node_container_ip("k3d-ckne-agent-0")
    command("docker", "run", "-d", "--name", "ckne-destination", "--network", "k3d-ckne",
            "python:3.13-alpine", "python", "-u", "-c",
            "from http.server import BaseHTTPRequestHandler,HTTPServer\n"
            "class Handler(BaseHTTPRequestHandler):\n"
            " def do_GET(self):\n"
            "  self.send_response(200); self.end_headers(); self.wfile.write(self.client_address[0].encode())\n"
            "HTTPServer(('0.0.0.0',8080),Handler).serve_forever()")
    destination = node_container_ip("ckne-destination")
    resource = obj("v1", "Pod", "sender", ns, spec={"nodeName": "k3d-ckne-server-0",
        "containers": [{"name": "client", "image": BUSYBOX, "command": ["sleep", "86400"]}]})
    resource["metadata"]["labels"] = {"app": "sender"}
    apply(resource)
    ready(ns)
    poll(lambda: host_request(f"http://{destination}:8080"), 30)
    (WORK / "egress-addresses.json").write_text(json.dumps({"gateway": endpoint, "destination": destination}, indent=2))

def setup_wireguard(ns):
    bootstrap_cluster(cilium=True, agents=1)
    cilium_install()
    namespace(ns)
    for name, node in (("primary", "server-0"), ("secondary", "agent-0")):
        apply(obj("v1", "Pod", name, ns, spec={"nodeName": f"k3d-ckne-{node}",
            "containers": [{"name": "client", "image": BUSYBOX,
                            "command": ["httpd", "-f", "-p", "8080", "-h", "/etc"]}]}))
    ready(ns)
    if not Path("/usr/local/bin/helm").exists():
        Path("/usr/local/bin/helm").symlink_to(STATE / "bin" / "helm")

def check_egress(ns):
    addresses = json.loads((WORK / "egress-addresses.json").read_text())
    observed = wget(ns, f"http://{addresses['destination']}:8080", "sender")
    assert observed == addresses["gateway"], f"The destination observed source address {observed}."

def check_wireguard(ns):
    config = get("configmap", "cilium-config", "kube-system")["data"]
    assert config["enable-wireguard"] == "true" and config["encrypt-node"] == "true"
    pods = json.loads(k("get", "pods", "-l", "k8s-app=cilium", "-o", "json", ns="kube-system"))["items"]
    assert len(pods) == 2, "Check both Cilium agents."
    for pod in pods:
        status = k("exec", pod["metadata"]["name"], "-c", "cilium-agent", "--",
                   "cilium-dbg", "encrypt", "status", ns="kube-system")
        assert "wireguard" in status.lower()
        assert re.search(r"(?im)(?:number of )?peers:\s*[1-9]", status), "Expected an encryption peer."
    ip = get("pod", "secondary", ns)["status"]["podIP"]
    assert "secondary" in wget(ns, f"http://{ip}:8080/hostname", pod="primary")

def setup_inference(ns):
    namespace(ns)
    version = "v1.6.2"
    source = f"https://github.com/kubernetes-sigs/gateway-api-inference-extension/releases/download/{version}/manifests.yaml"
    data = command("curl", "-fsSL", "--retry", "2", source, timeout=60)
    k("apply", "--server-side", "-f", "-", data=data, timeout=60)
    k("wait", "--for=condition=Established", "crd/inferencepools.inference.networking.k8s.io", "--timeout=45s")
    web(ns, "model", "model-fixture", port=8000, replicas=2)
    web(ns, "picker", "picker-fixture", port=9002)
    svc(ns, "picker", target=9002, port=9002, selector="picker")
    gateway_resource(ns)
    apply(route_resource(ns, [{"name": "picker", "port": 9002}], path="/v1"))
    ready(ns)

def check_inference(ns):
    pool = get("inferencepool", "model-pool", ns)["spec"]
    assert pool["selector"]["matchLabels"] == {"app": "model"}
    assert pool["targetPorts"] == [{"number": 8000}]
    ref = pool["endpointPickerRef"]
    assert ref["name"] == "picker" and ref["port"]["number"] == 9002
    route = get("httproute", "front", ns)
    backend = route["spec"]["rules"][0]["backendRefs"][0]
    assert (backend.get("group"), backend.get("kind"), backend["name"]) == (
        "inference.networking.k8s.io", "InferencePool", "model-pool")
