def setup_ipam(ns):
    namespace(ns)
    probe(ns)
    ready(ns)

def check_ipam(ns):
    pod = get("pod", "probe", ns)
    node = get("node", pod["spec"]["nodeName"])
    answer = json.loads((WORK / f"{ns}.json").read_text())
    ip = ipaddress.ip_address(pod["status"]["podIP"])
    cidr = ipaddress.ip_network(answer["allocation"])
    assert answer["node"] == node["metadata"]["name"] and answer["address"] == str(ip), "Wrong node or pod IP."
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
