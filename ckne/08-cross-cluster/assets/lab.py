"""Runtime for original CKNE labs. Rendered with a scenario-specific task list."""
from concurrent.futures import ThreadPoolExecutor
import ipaddress
import json
import os
from pathlib import Path
import re
from shutil import which
import subprocess
import sys
import time

HOME = Path.home()
STATE = HOME / ".ckne-lab"
WORK = HOME / "ckne"
BUSYBOX = "busybox:1.37.0"
HELM_VERSION = "v3.19.0"
ISTIO_VERSION = "1.32.0"
GATEWAY_VERSION = "v1.6.1"
APP_GROUP = "gateway.networking.k8s.io"
RESULTS = STATE / "results.json"
STARTED_AT = time.monotonic()
os.environ["PATH"] = f"{STATE / 'bin'}:{os.environ['PATH']}"

def setup_stage(message):
    pending = STATE / "progress.tmp"
    pending.write_text(message + "\n")
    pending.replace(STATE / "progress")
    print(f"[{int(time.monotonic() - STARTED_AT)}s] {message}", flush=True)

def command(*args, data=None, timeout=30):
    proc = subprocess.run(args, input=data, text=True, capture_output=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(f"{' '.join(args)}\n{proc.stdout}{proc.stderr}")
    return proc.stdout.strip()

def k(*args, ns=None, context=None, data=None, timeout=30):
    scope = ["--context", context] if context else []
    if ns:
        scope += ["-n", ns]
    return command("kubectl", "--request-timeout=20s", *scope, *args, data=data, timeout=timeout)

def apply(*objects, context=None):
    k("apply", "-f", "-", context=context, data=json.dumps({
        "apiVersion": "v1", "kind": "List", "items": list(objects),
    }))

def obj(api, kind, name, ns=None, **fields):
    meta = {"name": name}
    if ns:
        meta["namespace"] = ns
    return {"apiVersion": api, "kind": kind, "metadata": meta, **fields}

def namespace(ns, **labels):
    resource = obj("v1", "Namespace", ns)
    resource["metadata"]["labels"] = labels
    apply(resource)

def get(kind, name, ns=None, context=None):
    return json.loads(k("get", kind, name, "-o", "json", ns=ns, context=context))

def patch(kind, name, fields, ns=None):
    k("patch", kind, name, "--type=merge", "-p", json.dumps(fields), ns=ns)

def web(ns, name, body, port=8080, replicas=1, **options):
    labels = {"app": name}
    container = {"name": "web", "image": BUSYBOX, "ports": [{"containerPort": port}],
                 "command": ["sh", "-ec",
                             f"mkdir -p /www; printf '%s\\n' '{body}' >/www/index.html; "
                             f"exec httpd -f -p {port} -h /www"],
                 "readinessProbe": {"httpGet": {"path": "/", "port": port}}}
    template = {"metadata": {"labels": labels}, "spec": {"containers": [container]}}
    if options.get("account"):
        template["spec"]["serviceAccountName"] = options["account"]
    apply(obj("apps/v1", "Deployment", name, ns, spec={"replicas": replicas,
              "selector": {"matchLabels": labels}, "template": template}),
          context=options.get("context"))

def svc(ns, name, target=8080, *, selector=None, port=80, node_port=None, context=None):
    ports = {"name": "http", "port": port, "targetPort": target}
    spec = {"ports": [ports]}
    if selector is not None:
        spec["selector"] = {"app": selector}
    if node_port:
        spec["type"] = "NodePort"
        ports["nodePort"] = node_port
    apply(obj("v1", "Service", name, ns, spec=spec), context=context)

def probe(ns, name="probe", *, dns=None, account=None, context=None, image=BUSYBOX):
    resource = obj("v1", "Pod", name, ns, spec={"containers": [
        {"name": "client", "image": image, "command": ["sleep", "86400"]}]})
    resource["metadata"]["labels"] = {"app": name}
    if dns:
        resource["spec"]["dnsPolicy"] = "None"
        resource["spec"]["dnsConfig"] = dns
    if account:
        resource["spec"]["serviceAccountName"] = account
    apply(resource, context=context)

def run(ns, *args, pod="probe", context=None):
    return k("exec", pod, "-c", "client", "--", *args, ns=ns, context=context)

def wget(ns, url, pod="probe", context=None):
    return run(ns, "wget", "-qO-", "-T", "2", url, pod=pod, context=context)

def host_request(url, *args):
    return command("curl", "--noproxy", "*", "-fsS", "--max-time", "3", *args, url)

def install_binary(name, url, member=None):
    target = STATE / "bin" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        archive = STATE / f"{name}.download"
        command("curl", "--fail", "--silent", "--show-error", "--location", "--retry", "2",
                url, "-o", str(archive), timeout=120)
        if member:
            command("tar", "-xf", str(archive), "-C", str(target.parent), member)
            (target.parent / member).rename(target)
        else:
            archive.rename(target)
        target.chmod(0o755)
    return str(target)

def helm(*args, timeout=220):
    binary = install_binary("helm", f"https://get.helm.sh/helm-{HELM_VERSION}-linux-amd64.tar.gz",
                            "linux-amd64/helm")
    return command(binary, *args, timeout=timeout)

def install_istio(gateway=False):
    if gateway:
        setup_stage("Installing Gateway API definitions")
        gateway_crds()
    setup_stage("Installing Istio and waiting for its control plane")
    helm("repo", "add", "istio", "https://istio-release.storage.googleapis.com/charts", "--force-update")
    helm("upgrade", "--install", "istio-base", "istio/base", "--version", ISTIO_VERSION,
         "-n", "istio-system", "--create-namespace", "--wait", "--timeout", "180s")
    helm("upgrade", "--install", "istiod", "istio/istiod", "--version", ISTIO_VERSION,
         "-n", "istio-system", "--wait", "--timeout", "180s")

def gateway_crds():
    data = command("curl", "-fsSL", "--retry", "2",
                   f"https://github.com/kubernetes-sigs/gateway-api/releases/download/{GATEWAY_VERSION}/standard-install.yaml",
                   timeout=120)
    k("apply", "--server-side", "-f", "-", data=data, timeout=60)
    k("wait", "--for=condition=Established", "crd/gateways.gateway.networking.k8s.io",
      "crd/httproutes.gateway.networking.k8s.io", "--timeout=45s")

def poll(check, seconds=18):
    deadline = time.monotonic() + seconds
    while True:
        try:
            return check()
        except (OSError, RuntimeError, ValueError, AssertionError, KeyError, IndexError, TypeError, subprocess.TimeoutExpired):
            if time.monotonic() >= deadline:
                raise
            time.sleep(2)

def ready(ns, *, context=None):
    def workloads_exist():
        assert k("get", "pods", "-o", "name", ns=ns, context=context), f"No workloads in {ns}."

    poll(workloads_exist, 20)
    k("wait", "--for=condition=Ready", "pods", "--all", "--timeout=100s", ns=ns,
      context=context, timeout=105)

def verify(task):
    return TASKS[task][2](f"{PREFIX}{task}")

def read_answer_lines(ns, expected):
    path = WORK / f"{ns}.txt"
    values = [line.strip() for line in path.read_text().splitlines() if line.strip()]
    if len(values) != expected:
        raise ValueError(f"{path.name} requires {expected} values, one per line in the order shown.")
    return values

def install_packet_tools():
    tools = {"tcpdump": "tcpdump", "iptables": "iptables", "ip": "iproute2", "ping": "iputils-ping"}
    missing = [package for executable, package in tools.items() if not which(executable)]
    if not missing:
        return
    install = ("env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y",
               "--no-install-recommends", *missing)
    setup_stage(f"Installing packet tools ({', '.join(missing)})")
    try:
        command(*install, timeout=100)
    except RuntimeError as error:
        print(error, flush=True)
        setup_stage("Refreshing Ubuntu package lists")
        command("apt-get", "update", timeout=100)
        setup_stage(f"Installing packet tools ({', '.join(missing)})")
        command(*install, timeout=150)

def main():
    mode, *args = sys.argv[1:]
    STATE.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    if mode == "prepare":
        if (STATE / "ready").exists():
            return 0
        if PLATFORM in {"k3s", "k3s-istio"}:
            bootstrap_cluster()
        elif PLATFORM in {"kubeadm", "istio"}:
            setup_stage("Checking the Kubernetes API")
            poll(lambda: k("get", "--raw", "/readyz"), 60)
        if PLATFORM in {"istio", "k3s-istio"}:
            install_istio(gateway=True)
        if "packet" in SELECTION:
            install_packet_tools()
        for index, task in enumerate(SELECTION, start=1):
            title, setup, _ = TASKS[task]
            setup_stage(f"Preparing task {index}/{len(SELECTION)}: {title}")
            setup(f"{PREFIX}{task}")
        setup_stage("Setup complete")
        (STATE / "ready").touch()
        return 0
    if not (STATE / "ready").exists():
        print("Setup is pending. See ~/.ckne-lab/setup.log.", file=sys.stderr)
        return 1
    if mode == "start" and not args:
        try:
            with (STATE / "started").open("x") as stream:
                stream.write(str(int(time.time())))
        except FileExistsError:
            pass
        start = int((STATE / "started").read_text())
        print(f"{max(0, MINUTES * 60 - (int(time.time()) - start)) // 60} whole minutes remaining.")
        return 0
    if mode == "check" and len(args) == 1 and args[0] in SELECTION:
        try:
            poll(lambda: verify(args[0]), 8)
        except (OSError, RuntimeError, ValueError, KeyError, IndexError, TypeError, AssertionError, subprocess.TimeoutExpired) as exc:
            print(f"Pending: {TASKS[args[0]][0]}\n{exc}")
            return 1
        print(f"Passed: {TASKS[args[0]][0]}")
        return 0
    if mode == "grade" and not args:
        grade = {}
        for task in SELECTION:
            try:
                verify(task)
                grade[task] = POINTS[task]
            except (OSError, RuntimeError, ValueError, KeyError, IndexError, TypeError, AssertionError, subprocess.TimeoutExpired):
                grade[task] = 0
            print(f"{task:>3}  {grade[task]:>2}/{POINTS[task]:<2} {TASKS[task][0]}", flush=True)
        print(f"Score: {sum(grade.values())}/{sum(POINTS[task] for task in SELECTION)}")
        RESULTS.write_text(json.dumps(grade))
        return 0
    print("Use lab.py prepare, check <task>, start, or grade.", file=sys.stderr)
    return 2

def setup_ipam(ns):
    namespace(ns)
    probe(ns)
    ready(ns)

def check_ipam(ns):
    node_name, address, allocation = read_answer_lines(ns, 3)
    pod = get("pod", "probe", ns)
    node = get("node", pod["spec"]["nodeName"])
    ip = ipaddress.ip_address(pod["status"]["podIP"])
    cidr = ipaddress.ip_network(allocation)
    assert node_name == node["metadata"]["name"] and address == str(ip), "Wrong node or Pod IP."
    assert ip in cidr, "The allocation must contain the pod IP."
    if node["spec"].get("podCIDR"):
        assert str(cidr) == node["spec"]["podCIDR"], "Use the node's PodCIDR."
    else:
        cilium_node = get("ciliumnode", node["metadata"]["name"])
        assert str(cidr) in cilium_node["spec"]["ipam"]["podCIDRs"], "Use the Cilium allocation."

def setup_packet(ns):
    left, right = f"{ns}a", f"{ns}b"
    command("ip", "netns", "add", left)
    command("ip", "netns", "add", right)
    command("ip", "link", "add", "left", "netns", left, "type", "veth", "peer", "name", "right", "netns", right)
    for endpoint, link, address in [(left, "left", "192.0.2.1/30"), (right, "right", "192.0.2.2/30")]:
        command("ip", "-n", endpoint, "addr", "add", address, "dev", link)
        command("ip", "-n", endpoint, "link", "set", link, "up")
        command("ip", "-n", endpoint, "link", "set", "lo", "up")
    command("ip", "netns", "exec", right, "iptables", "-A", "INPUT", "-p", "icmp", "-j", "DROP")

def check_packet(ns):
    command("ip", "netns", "exec", ns + "a", "ping", "-c", "1", "-W", "2", "192.0.2.2")
    command("ip", "-n", ns + "b", "addr", "show", "dev", "right")
    trace = (WORK / f"{ns}.txt").read_text()
    assert "echo request" in trace and "echo reply" in trace, "Capture both ICMP directions with tcpdump."

def setup_dns(ns):
    namespace(ns)
    web(ns, "ledger", "ledger-ready")
    svc(ns, "ledger", selector="ledger")
    probe(ns, dns={"nameservers": ["192.0.2.53"]})
    ready(ns)

def check_dns(ns):
    pod = get("pod", "probe", ns)
    assert pod["spec"].get("dnsPolicy") == "ClusterFirst", "Use ClusterFirst pod DNS."
    assert wget(ns, "http://ledger") == "ledger-ready", "The service must resolve from the client."

def setup_service(ns):
    namespace(ns)
    port = 9090 if PREFIX == "mock" else 8080
    web(ns, "catalog", "catalog-ready", port)
    svc(ns, "catalog", target=7070, selector="catalog")
    probe(ns)
    ready(ns)

def check_service(ns):
    service = get("svc", "catalog", ns)
    assert service["spec"]["ports"][0]["port"] == 80, "Keep client port 80."
    assert wget(ns, "http://catalog") == "catalog-ready", "The Service must reach the catalog workload."

def setup_endpoints(ns):
    namespace(ns)
    web(ns, "archive", "archive-ready")
    svc(ns, "archive")
    probe(ns)
    ready(ns)

def check_endpoints(ns):
    assert not get("svc", "archive", ns)["spec"].get("selector"), "Keep the Service selectorless."
    assert wget(ns, "http://archive") == "archive-ready", "The manually managed backend did not respond."

def setup_coredns(ns):
    namespace(ns)
    web(ns, "inventory", "inventory-ready")
    svc(ns, "inventory", selector="inventory")
    probe(ns)
    ready(ns)

def check_coredns(ns):
    alias = f"stock-{ns}.lab.test"
    assert wget(ns, f"http://{alias}") == "inventory-ready", "The CoreDNS alias must resolve from an unchanged Pod."
    assert wget(ns, "http://inventory") == "inventory-ready", "Normal cluster Service DNS must still work."

def setup_nodeport(ns):
    namespace(ns)
    web(ns, "dispatch", "dispatch-ready")
    svc(ns, "dispatch", selector="dispatch")
    ready(ns)

def check_nodeport(ns):
    service = get("svc", "dispatch", ns)
    assert service["spec"]["type"] == "NodePort" and service["spec"]["ports"][0]["nodePort"] == 31089
    nodes = json.loads(k("get", "nodes", "-o", "json"))["items"]
    ip = next(address["address"] for address in nodes[0]["status"]["addresses"] if address["type"] == "InternalIP")
    assert host_request(f"http://{ip}:31089") == "dispatch-ready", "NodePort must serve the expected backend."

def setup_ready(ns):
    namespace(ns)
    web(ns, "checkout", "checkout-ready", replicas=2)
    svc(ns, "checkout", selector="checkout")
    ready(ns)
    k("patch", "deploy", "checkout", "--type=json", "-p", json.dumps([
        {"op": "replace", "path": "/spec/template/spec/containers/0/readinessProbe/httpGet/port", "value": 4040}
    ]), ns=ns)
    poll(lambda: require_rollout_problem(ns))

def require_rollout_problem(ns):
    deploy = get("deploy", "checkout", ns)
    assert deploy["status"].get("updatedReplicas", 0) > 0
    pods = json.loads(k("get", "pods", "-o", "json", ns=ns))["items"]
    assert any(pod["status"].get("containerStatuses", [{}])[0].get("ready") is False
               for pod in pods if pod["status"].get("containerStatuses"))

def check_ready(ns):
    deployment = get("deploy", "checkout", ns)
    assert deployment["spec"]["replicas"] == 2, "Keep both replicas."
    assert deployment["status"].get("availableReplicas") == 2, "Both replicas must become available."
    slices = json.loads(k("get", "endpointslice", "-l", "kubernetes.io/service-name=checkout",
                          "-o", "json", ns=ns))["items"]
    ready_count = sum(endpoint["conditions"].get("ready", False)
                      for item in slices for endpoint in item["endpoints"])
    assert ready_count == 2, "Both endpoints must be ready in the Service."

def setup_isolation(ns):
    namespace(ns)
    web(ns, "records", "records-ready")
    svc(ns, "records", selector="records")
    probe(ns, "reader")
    probe(ns, "visitor")
    ready(ns)

def check_isolation(ns):
    assert wget(ns, "http://records", "reader") == "records-ready", "Keep reader access."
    records = get("svc", "records", ns)["spec"]["clusterIP"]
    # BusyBox returns 1 for an unreachable socket. A functioning exec is required.
    status = run(ns, "sh", "-c",
                 'wget -qO- -T 2 "http://$1" >/dev/null 2>&1; printf "%s" "$?"',
                 "check", records, pod="visitor")
    assert status == "1", "Visitor can still reach the service."
    assert json.loads(k("get", "networkpolicies", "-o", "json", ns=ns))["items"], "Create a NetworkPolicy."

def gateway_resource(ns, *, tls=False):
    listener = {"name": "https" if tls else "http", "port": 443 if tls else 80,
                "protocol": "HTTPS" if tls else "HTTP", "hostname": f"{ns}.lab.test"}
    if tls:
        listener["tls"] = {"mode": "Terminate", "certificateRefs": [{"name": "gateway-tls"}]}
    apply(obj(f"{APP_GROUP}/v1", "Gateway", "front", ns, spec={
        "gatewayClassName": "istio", "listeners": [listener],
        "infrastructure": {"parametersRef": {"group": "", "kind": "ConfigMap", "name": "gateway-options"}}
    }), obj("v1", "ConfigMap", "gateway-options", ns,
           data={"service": "spec:\n  type: ClusterIP\n"}))

def route_resource(ns, refs, path="/", *, name="front"):
    rule = {"matches": [{"path": {"type": "PathPrefix", "value": path}}],
            "backendRefs": refs}
    return obj(f"{APP_GROUP}/v1", "HTTPRoute", name, ns, spec={
        "parentRefs": [{"name": "front"}], "hostnames": [f"{ns}.lab.test"], "rules": [rule]})

def gateway_request(ns, path="/", *, tls=False):
    port = 443 if tls else 80
    loopback = 18443 if tls else 18080
    url = f"{'https' if tls else 'http'}://{ns}.lab.test:{loopback}{path}"
    relay = subprocess.Popen(["kubectl", "-n", ns, "port-forward", "--address", "127.0.0.1",
                              "service/front-istio", f"{loopback}:{port}"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        extra = ["--cacert", str(WORK / f"{ns}-ca.pem")] if tls else []
        return poll(lambda: host_request(url, "--resolve", f"{ns}.lab.test:{loopback}:127.0.0.1", *extra), 5)
    finally:
        relay.terminate()
        relay.wait(timeout=5)

def setup_route(ns):
    namespace(ns)
    web(ns, "weather", "weather-ready")
    svc(ns, "weather", selector="weather")
    gateway_resource(ns)
    target = "stale" if PREFIX == "mock" else "forecast"
    apply(route_resource(ns, [{"name": target, "port": 80}], path="/weather"))
    ready(ns)

def check_route(ns):
    assert gateway_request(ns, "/weather") == "weather-ready", "The Gateway must serve /weather."

def setup_weights(ns):
    namespace(ns)
    for name in ("stable", "canary"):
        web(ns, name, name)
        svc(ns, name, selector=name)
    gateway_resource(ns)
    apply(route_resource(ns, [{"name": "stable", "port": 80, "weight": 100},
                              {"name": "canary", "port": 80, "weight": 0}]))
    ready(ns)

def check_weights(ns):
    refs = get("httproute", "front", ns)["spec"]["rules"][0]["backendRefs"]
    weights = {ref["name"]: ref.get("weight", 1) for ref in refs}
    expected = 4 if PREFIX == "mock" else 3
    assert len(refs) == 2 and weights["canary"] > 0 and weights["stable"] == expected * weights["canary"]
    assert gateway_request(ns) in {"stable", "canary"}, "Send traffic through the Gateway."

def setup_tls(ns):
    namespace(ns)
    web(ns, "secure", "secure-ready")
    svc(ns, "secure", selector="secure")
    gateway_resource(ns, tls=True)
    apply(route_resource(ns, [{"name": "secure", "port": 80}]))
    # Keep issuance local to the sandbox. cert-manager uses this CA as an Issuer.
    ca = WORK / f"{ns}-ca.pem"
    key = STATE / f"{ns}-ca.key"
    command("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
            "-subj", "/CN=CKNE training CA", "-keyout", str(key), "-out", str(ca))
    helm("upgrade", "--install", "cert-manager", "oci://quay.io/jetstack/charts/cert-manager",
         "--version", "v1.20.4", "--namespace", "cert-manager", "--create-namespace",
         "--set", "crds.enabled=true", "--wait", "--timeout", "180s")
    k("create", "secret", "tls", "lab-ca", "--cert", str(ca), "--key", str(key), ns=ns)
    poll(lambda: apply(obj("cert-manager.io/v1", "Issuer", "lab-ca", ns, spec={
        "ca": {"secretName": "lab-ca"}})), 45)
    ready(ns)

def check_tls(ns):
    certificates = json.loads(k("get", "certificate", "-o", "json", ns=ns))["items"]
    assert any(cert["spec"]["secretName"] == "gateway-tls" and
               any(item["type"] == "Ready" and item["status"] == "True"
                   for item in cert.get("status", {}).get("conditions", [])) for cert in certificates)
    assert gateway_request(ns, tls=True) == "secure-ready", "Verify TLS trust and hostname through the Gateway."

def setup_auth(ns):
    namespace(ns, **{"istio-injection": "enabled"})
    for name in ("operator", "guest"):
        apply(obj("v1", "ServiceAccount", name, ns))
        probe(ns, name, account=name)
    web(ns, "reports", "reports-ready")
    svc(ns, "reports", selector="reports")
    ready(ns)

def check_auth(ns):
    strict = json.loads(k("get", "peerauthentication", "-o", "json", ns=ns))["items"]
    assert any(policy["spec"].get("mtls", {}).get("mode") == "STRICT" for policy in strict)
    assert wget(ns, "http://reports", pod="operator") == "reports-ready", "Preserve the operator's access."
    # Inspect the HTTP reply. A general timeout or broken workload is not a pass.
    reply = run(ns, "sh", "-c", "wget -SO- -T 3 http://reports 2>&1 || true", pod="guest")
    assert re.search(r"HTTP/\S+ 403\b", reply), "The guest must receive HTTP 403."

def setup_l7(ns):
    namespace(ns)
    web(ns, "manual", "runbook")
    svc(ns, "manual", selector="manual")
    gateway_resource(ns)
    apply(route_resource(ns, [{"name": "manual", "port": 80}], path="/old"))
    ready(ns)

def check_l7(ns):
    assert gateway_request(ns, "/reference") == "runbook"
    route = get("httproute", "front", ns)
    assert all(match["path"]["value"] != "/old" for rule in route["spec"]["rules"] for match in rule["matches"])

def setup_egress_policy(ns):
    namespace(ns)
    for target in ("registry", "sandbox"):
        web(ns, target, target)
        svc(ns, target, selector=target)
    probe(ns, "builder")
    probe(ns, "unrestricted")
    ready(ns)

def check_egress_policy(ns):
    registry = get("svc", "registry", ns)["spec"]["clusterIP"]
    sandbox = get("svc", "sandbox", ns)["spec"]["clusterIP"]
    assert wget(ns, f"http://{registry}", pod="builder") == "registry"
    assert wget(ns, f"http://{sandbox}", pod="unrestricted") == "sandbox"
    status = run(ns, "sh", "-c",
                 'wget -qO- -T 2 "http://$1" >/dev/null 2>&1; printf "%s" "$?"',
                 "check", sandbox, pod="builder")
    assert status == "1", "Block only the builder's path to sandbox."
    assert any("Egress" in policy["spec"].get("policyTypes", [])
               for policy in json.loads(k("get", "netpol", "-o", "json", ns=ns))["items"])

def simple_pod(ns, name, image, ports, *, command_line=None, args=None, config=None, env=None):
    container = {"name": name, "image": image, "ports": [{"containerPort": port} for port in ports]}
    spec = {"containers": [container]}
    if command_line:
        container["command"] = command_line
    if args:
        container["args"] = args
    if env:
        container["env"] = [{"name": key, "value": value} for key, value in env.items()]
    if config:
        spec["volumes"] = [{"name": "config", "configMap": {"name": config}}]
        container["volumeMounts"] = [{"name": "config", "mountPath": "/fixture", "readOnly": True}]
    resource = obj("v1", "Pod", name, ns, spec=spec)
    resource["metadata"]["labels"] = {"app": name}
    apply(resource)

def setup_metrics(ns):
    namespace(ns)
    metrics = ('# TYPE edge_request_duration_seconds gauge\n'
               'edge_request_duration_seconds{backend="routing"} 0.081\n'
               'edge_request_duration_seconds{backend="settlement"} 0.642\n'
               'edge_request_duration_seconds{backend="reporting"} 0.193\n')
    if PREFIX == "mock":
        metrics = metrics.replace("0.081", "0.781")
    apply(obj("v1", "ConfigMap", "fixtures", ns, data={"metrics": metrics,
        "prometheus.yml": "global:\n  scrape_interval: 3s\nscrape_configs:\n"
                          "  - job_name: edge\n    fallback_scrape_protocol: PrometheusText0.0.4\n    static_configs:\n      - targets: ['exporter:8080']\n"}))
    simple_pod(ns, "exporter", BUSYBOX, [8080], command_line=["httpd", "-f", "-p", "8080", "-h", "/fixture"],
               config="fixtures")
    svc(ns, "exporter", selector="exporter", port=8080)
    simple_pod(ns, "prometheus", "prom/prometheus:v3.5.0", [9090],
               args=["--config.file=/fixture/prometheus.yml", "--storage.tsdb.path=/prometheus"],
               config="fixtures")
    svc(ns, "prometheus", selector="prometheus", port=9090, target=9090)
    probe(ns)
    ready(ns)

def check_metrics(ns):
    backend, seconds = read_answer_lines(ns, 2)
    wanted = ("routing", 0.781) if PREFIX == "mock" else ("settlement", 0.642)
    assert (backend, float(seconds)) == wanted, "Report the maximum and its backend."

def setup_trace(ns):
    namespace(ns)
    simple_pod(ns, "jaeger", "jaegertracing/all-in-one:1.76.0", [16686, 9411],
               env={"COLLECTOR_ZIPKIN_HOST_PORT": ":9411"})
    svc(ns, "jaeger", selector="jaeger", port=16686, target=16686)
    svc(ns, "collector", selector="jaeger", port=9411, target=9411)
    probe(ns)
    ready(ns)
    durations = [18000, 380000, 70000] if PREFIX == "mock" else [18000, 38000, 490000]
    start = time.time_ns() // 1000
    trace_id = "5a99ee08123456a1"
    spans = []
    for index, (service, name, duration) in enumerate(zip(
            ("edge", "pricing", "billing"), ("POST /submit", "resolve-quote", "commit-ledger"), durations), 1):
        spans.append({"traceId": trace_id, "id": f"{index:016x}", "name": name,
                      "timestamp": start + (index - 1) * 10000, "duration": duration,
                      "localEndpoint": {"serviceName": service}})
        if index > 1:
            spans[-1]["parentId"] = "0000000000000001"
    # The span for the ingress request encloses the backend work.
    spans[0]["duration"] = 620000
    poll(lambda: run(ns, "wget", "-qO-", "-T", "2", "--header", "Content-Type: application/json",
                     f"--post-data={json.dumps(spans)}", "http://collector:9411/api/v2/spans"), 45)

def check_trace(ns):
    service, operation, microseconds = read_answer_lines(ns, 3)
    wanted = ("pricing", "resolve-quote", 380000) if PREFIX == "mock" else ("billing", "commit-ledger", 490000)
    assert (service, operation, int(microseconds)) == wanted, "Report the longest non-root span."

def setup_logs(ns):
    namespace(ns)
    good = 'edge request_id=r887 route=orders status=200 upstream=10.10.0.18:8080 detail=ok'
    issue = ('edge request_id=r888 route=orders status=503 upstream=none detail=no_healthy_upstream'
             if PREFIX == "mock" else 'edge request_id=r888 route=orders status=504 upstream=10.10.0.42:8080 detail=upstream_timeout')
    simple_pod(ns, "proxy", BUSYBOX, [], command_line=[
        "sh", "-ec", f"printf '%s\\n' '{good}' '{issue}'; sleep 86400"])
    ready(ns)

def check_logs(ns):
    request_id, status, detail = read_answer_lines(ns, 3)
    wanted = (503, "no_healthy_upstream") if PREFIX == "mock" else (504, "upstream_timeout")
    assert (request_id, int(status), detail) == ("r888", *wanted), "Report the values from the requested log entry."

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

TASKS = {
    'ipam': ('Trace a Pod IP to its allocation', setup_ipam, check_ipam),
    'packet': ('Recover a broken packet path', setup_packet, check_packet),
    'dns': ('Repair Pod DNS', setup_dns, check_dns),
    'service': ("Restore a Service's backend port", setup_service, check_service),
    'endpoints': ('Publish a manually managed backend', setup_endpoints, check_endpoints),
    'coredns': ('Add a CoreDNS alias', setup_coredns, check_coredns),
    'ready': ("Recover a rollout's endpoints", setup_ready, check_ready),
    'nodeport': ('Expose a workload at a fixed port', setup_nodeport, check_nodeport),
    'route': ('Repair an HTTPRoute', setup_route, check_route),
    'weights': ('Shift traffic to a canary', setup_weights, check_weights),
    'l7': ('Move an application to a new route', setup_l7, check_l7),
    'isolation': ('Limit ingress to an approved client', setup_isolation, check_isolation),
    'tls': ('Issue and verify a Gateway certificate', setup_tls, check_tls),
    'auth': ('Use mesh identity to authorize requests', setup_auth, check_auth),
    'egress_policy': ('Restrict outbound traffic', setup_egress_policy, check_egress_policy),
    'metrics': ('Identify the slow backend in Prometheus', setup_metrics, check_metrics),
    'trace': ('Find the slowest downstream span', setup_trace, check_trace),
    'logs': ('Audit the failing request', setup_logs, check_logs),
    'cni': ('Install Cilium without kube-proxy', setup_cni, check_cni),
    'multus': ('Attach a secondary Pod network', setup_multus, check_multus),
    'mesh': ('Discover and balance across two clusters', setup_mesh, check_mesh),
    'egress': ('Route traffic through a Cilium egress node', setup_egress, check_egress),
    'wireguard': ('Enable Cilium WireGuard encryption', setup_wireguard, check_wireguard),
    'inference': ('Configure an inference-aware backend', setup_inference, check_inference),
}
POINTS = {'ipam': 5, 'packet': 5, 'dns': 5, 'service': 5, 'endpoints': 5, 'coredns': 5, 'ready': 5, 'nodeport': 5, 'route': 5, 'weights': 8, 'l7': 7, 'isolation': 6, 'tls': 7, 'auth': 7, 'egress_policy': 5, 'metrics': 5, 'trace': 5, 'logs': 5, 'cni': 0, 'multus': 0, 'mesh': 0, 'egress': 0, 'wireguard': 0, 'inference': 0}

if __name__ == "__main__":
    settings = json.loads(Path(__file__).with_name("plan.json").read_text())
    PLATFORM = settings["platform"]
    PREFIX = settings["prefix"]
    SELECTION = settings["tasks"]
    MINUTES = settings["minutes"]
    sys.exit(main())
