"""Generate and validate the plain Killercoda scenario files."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from content import CNI, OBSERVE, SECURITY, SERVICE, TRAFFIC, MOCK_A, MOCK_B, SCENARIOS, TASKS

ROOT = Path(__file__).resolve().parents[1]
LAB_DIR = "ckne"
SOURCES = ("runtime", "core", "services", "observability", "advanced")
ALLOWED = ("https://docs.linuxfoundation.org/tc-docs/certification/"
           "certification-resources-allowed#certified-kubernetes-network-engineer-ckne")
INTRO = """This scenario creates a dedicated practice environment. Wait for **CKNE lab ready** in the terminal.

- Use the namespace or context named in each task.
- Put requested answer files in `~/ckne`.
- If setup stops, see `~/.ckne-lab/setup.log` and start a fresh session to retry.
"""
PRACTICE = """Use **CHECK** on each task. Expand the guidance after attempting the task yourself."""
MOCK = """Start the clock once the environment is ready.

```bash
python3 ~/lab.py start
```{{exec}}

Work through the tasks in any order. About seven minutes per task is the pace for the full mock. If you get stuck, go to the next task and come back. Use the [official list of allowed documentation]({allowed}) during this practice run.

Check remaining time by rerunning the start command. Score your work at the end. The countdown is advisory and the scoring rules are specific to this course.

```bash
python3 ~/lab.py grade
```{{exec}}
"""
SETUP = """#!/usr/bin/env bash
set -u
state="$HOME/.ckne-lab"
mkdir -p "$state"
if python3 "$HOME/lab.py" prepare >"$state/setup.log" 2>&1; then
    touch "$state/ready"
else
    touch "$state/failed"
fi
"""
# Killercoda sends foreground commands directly to the learner's shell.
FOREGROUND = 'bash "$HOME/ckne-wait.sh"\n'
WAIT = r"""#!/usr/bin/env bash
state="$HOME/.ckne-lab"
start=$SECONDS
frames='|/-\'
frame=0
previous=''

while (( SECONDS - start < 960 )); do
    if [[ -f "$state/ready" ]]; then
        if [[ -t 1 ]]; then printf '\r\033[K'; fi
        printf 'CKNE lab ready.\n'
        exit 0
    fi
    if [[ -f "$state/failed" ]]; then
        if [[ -t 1 ]]; then printf '\r\033[K'; fi
        printf 'Setup failed. See %s/setup.log\n' "$state"
        tail -n 20 "$state/setup.log"
        exit 1
    fi
    stage='Waiting for setup to start'
    if [[ -s "$state/progress" ]]; then
        IFS= read -r stage < "$state/progress"
    fi
    elapsed=$((SECONDS - start))
    if [[ -t 1 ]]; then
        printf '\r\033[K%s Preparing the CKNE lab [%02d:%02d] %s' "${frames:frame:1}" \
            "$((elapsed / 60))" "$((elapsed % 60))" "$stage"
        frame=$(((frame + 1) % ${#frames}))
    elif [[ "$stage" != "$previous" ]]; then
        printf 'Preparing the CKNE lab [%02d:%02d] %s\n' "$((elapsed / 60))" "$((elapsed % 60))" "$stage"
        previous=$stage
    fi
    sleep 0.25
done
if [[ -t 1 ]]; then printf '\r\033[K'; fi
printf 'Setup is still running after 16 minutes. See %s/setup.log\n' "$state"
exit 1
"""

def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"

def scoped(text, ns):
    # Prompts also contain literal JSON and tool syntax.
    return text.replace("{ns}", ns)

def runtime():
    sources = "\n\n".join((ROOT / "authoring" / f"{name}.py").read_text().rstrip()
                            for name in SOURCES)
    table = "\n".join(f"    {name!r}: ({task.title!r}, setup_{name}, check_{name}),"
                        for name, task in TASKS.items())
    suffix = f"\n\nTASKS = {{\n{table}\n}}\n"
    suffix += f"POINTS = { {name: task.points for name, task in TASKS.items()}!r}\n"
    suffix += '''
if __name__ == "__main__":
    settings = json.loads(Path(__file__).with_name("plan.json").read_text())
    PLATFORM = settings["platform"]
    PREFIX = settings["prefix"]
    SELECTION = settings["tasks"]
    MINUTES = settings["minutes"]
    sys.exit(main())
'''
    return sources + suffix

def render():
    files = {"structure.json": json_text({"items": [{"path": LAB_DIR}]}),
             f"{LAB_DIR}/structure.json": json_text({
                 "title": "CKNE Practice Labs", "description": "Original Kubernetes networking labs and timed practice.",
                 "items": [{"path": scenario[0]} for scenario in SCENARIOS]})}
    runner = runtime()
    for slug, title, description, platform, tasks, minutes, exam in SCENARIOS:
        prefix = "mock" if exam else "lab"
        root = f"{LAB_DIR}/{slug}"
        steps = []
        intro = INTRO
        if slug == "12-mock-full":
            intro += "\nUse a Killercoda session that allows more than two hours. The free session is limited to one hour. Sections A and B have the same questions in shorter sessions.\n"
        elif exam:
            intro += "\nYou have 45 minutes for this section after setup. Add the A and B scores to get your score out of 100.\n"
        intro += "\n" + (MOCK.replace("{allowed}", ALLOWED) if exam else PRACTICE) + "\n"
        files[f"{root}/intro.md"] = intro.rstrip() + "\n"
        for position, name in enumerate(tasks, 1):
            task = TASKS[name]
            ns = prefix + name
            text = scoped(task.mock or task.prompt if exam else task.prompt, ns)
            if task.answer_lines:
                layout = "\n".join(f"<{field}>" for field in task.answer_lines)
                text += (f"\n\nSave the answer in `~/ckne/{ns}.txt` as plain text with one value per line "
                         "in the order shown. Replace each placeholder, including the angle brackets, "
                         f"with the value you found.\n\n```text\n{layout}\n```")
            if exam:
                text += f"\n\n**{task.points} points**"
            text += f"\n\n<details>\n<summary>Theory</summary>\n\n{task.theory}\n\n</details>"
            if not exam:
                text += ("\n\n<details>\n<summary>Guidance and verification</summary>\n\n"
                         + scoped(task.guide, ns) + f"\n\n[Reference]({task.reference})\n\n</details>")
            path = f"task-{position:02d}"
            files[f"{root}/{path}.md"] = text + "\n"
            step = {"title": f"{position:02d}. {task.title}", "text": f"{path}.md"}
            if not exam:
                verify = f"{path}.sh"
                files[f"{root}/{verify}"] = f'#!/usr/bin/env bash\nexec python3 "$HOME/lab.py" check {name}\n'
                step["verify"] = verify
            steps.append(step)
        files[f"{root}/finish.md"] = (
            "Run the grader when time is up. It prints each task's points.\n\n"
            "```bash\npython3 ~/lab.py grade\n```{{exec}}\n"
            if exam else "Review any checks you missed, then continue with the next scenario.\n")
        files[f"{root}/setup.sh"] = SETUP
        files[f"{root}/wait.sh"] = FOREGROUND
        files[f"{root}/assets/ckne-wait.sh"] = WAIT
        files[f"{root}/assets/lab.py"] = runner
        files[f"{root}/assets/plan.json"] = json_text(dict(platform=platform, prefix=prefix, tasks=tasks, minutes=minutes))
        image = {"kubeadm": "kubernetes-kubeadm-1node", "istio": "kubernetes-kubeadm-1node-4GB"}.get(platform, "ubuntu-4GB")
        if "trace" in tasks and not exam:
            image = "kubernetes-kubeadm-1node-4GB"
        files[f"{root}/index.json"] = json_text({
            "title": title, "description": description,
            "details": {
                "intro": {"text": "intro.md", "background": "setup.sh", "foreground": "wait.sh"},
                "steps": steps, "finish": {"text": "finish.md"},
                "assets": {"host01": [{"file": "ckne-wait.sh", "target": "~/"},
                                      {"file": "lab.py", "target": "~/"},
                                      {"file": "plan.json", "target": "~/"}]},
            },
            "backend": {"imageid": image},
        })
    return files

def validate(files):
    exam_tasks = MOCK_A + MOCK_B
    totals = {domain: sum(TASKS[task].points for task in exam_tasks if TASKS[task].domain == domain)
              for domain in (CNI, SERVICE, TRAFFIC, SECURITY, OBSERVE)}
    assert len(set(exam_tasks)) == len(exam_tasks) == 18
    assert list(totals.values()) == [15, 25, 20, 25, 15], totals
    assert set(TASKS) == {name for item in SCENARIOS for name in item[4]}
    for path, data in files.items():
        source = Path(path)
        if source.suffix == ".py":
            compile(data, path, "exec")
        elif source.suffix == ".sh":
            subprocess.run(["bash", "-n"], input=data, text=True, check=True)
        elif source.name == "index.json":
            details = json.loads(data)["details"]
            for part in (details["intro"], details["finish"], *details["steps"]):
                for reference in part.values():
                    assert str(source.parent / reference) in files or part.get("title") == reference
            for asset in details["assets"]["host01"]:
                assert str(source.parent / "assets" / asset["file"]) in files
        elif source.name == "structure.json":
            for item in json.loads(data)["items"]:
                group = source.parent / item["path"]
                assert any(str(group / f"{name}.json") in files for name in ("index", "structure"))
    with tempfile.TemporaryDirectory() as folder:
        program = Path(folder) / "lab.py"
        program.write_text(runtime())
        scope = {"__name__": "__build_check__"}
        exec(compile(program.read_text(), str(program), "exec"), scope)
        assert set(scope["TASKS"]) == set(TASKS)
        for title, setup, check in scope["TASKS"].values():
            assert title and callable(setup) and callable(check)
    validate_foreground(files)

def validate_foreground(files):
    scenario = f"{LAB_DIR}/{SCENARIOS[0][0]}"
    details = json.loads(files[f"{scenario}/index.json"])["details"]
    foreground = files[f"{scenario}/{details['intro']['foreground']}"]
    with tempfile.TemporaryDirectory() as folder:
        home = Path(folder)
        for asset in details["assets"]["host01"]:
            if asset["target"] == "~/":
                name = asset["file"]
                (home / name).write_text(files[f"{scenario}/assets/{name}"])
        state = home / ".ckne-lab"
        state.mkdir()
        (state / "setup.log").write_text("Example setup error\n")
        for marker, message, status in (
            ("ready", "CKNE lab ready.", 0),
            ("failed", "Example setup error", 1),
        ):
            flag = state / marker
            flag.touch()
            result = subprocess.run(
                ["bash", "--noprofile", "--norc", "-i"],
                input=foreground + 'printf "Shell still open after status %s\\n" "$?"\n',
                env={**os.environ, "HOME": str(home)},
                text=True, capture_output=True, timeout=5, check=True,
            )
            assert message in result.stdout, result.stdout
            assert f"Shell still open after status {status}" in result.stdout, result.stdout
            flag.unlink()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    files = render()
    validate(files)
    differences = []
    for path, data in files.items():
        destination = ROOT / path
        if options.check:
            if not destination.exists() or destination.read_text() != data:
                differences.append(path)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(data)
    if options.check:
        extra = {str(path.relative_to(ROOT)) for path in (ROOT / LAB_DIR).rglob("*") if path.is_file()} - set(files)
        differences.extend(sorted(extra))
    if differences:
        sys.exit("Stale generated files:\n" + "\n".join(differences))
    print(f"{len(SCENARIOS)} scenarios, {len(TASKS)} unique tasks, 18 mock tasks, 100 points.")

if __name__ == "__main__":
    main()
