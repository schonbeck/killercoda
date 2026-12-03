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
