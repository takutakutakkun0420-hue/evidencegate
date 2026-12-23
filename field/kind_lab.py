"""Opt-in only. Create a unique disposable kind cluster, never select a user context."""

import sys, json, secrets, subprocess, os, tempfile, time, base64, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "frozen"))
from ownership import resolve
from evaluate import check

SQL = """CREATE TABLE eg_probe(id int primary key,n int);
INSERT INTO eg_probe VALUES(1,0);
CREATE FUNCTION available() RETURNS bool LANGUAGE plpgsql AS $$
BEGIN
 PERFORM id FROM eg_probe WHERE id=1 FOR UPDATE NOWAIT;
 RETURN FOUND;
EXCEPTION WHEN lock_not_available THEN RETURN false;
END; $$;"""


def pod(mode, image):
    env = [
        dict(name="PGHOST", value="db"),
        dict(name="PGUSER", value="postgres"),
        dict(
            name="PGPASSWORD", valueFrom={"secretKeyRef": {"name": "lab", "key": "pw"}}
        ),
    ]
    return dict(
        automountServiceAccountToken=False,
        terminationGracePeriodSeconds=30,
        containers=[
            dict(
                name="client",
                image=image,
                imagePullPolicy="Never",
                env=env,
                args=[mode],
            )
        ],
    )


def deploy(mode, image):
    tags = {"app": "api"}
    return dict(
        apiVersion="apps/v1",
        kind="Deployment",
        metadata=dict(name="api"),
        spec=dict(
            replicas=1,
            selector=dict(matchLabels=tags),
            template=dict(metadata=dict(labels=tags), spec=pod(mode, image)),
        ),
    )


def job(image):
    return dict(
        apiVersion="batch/v1",
        kind="Job",
        metadata=dict(name="external"),
        spec=dict(
            backoffLimit=0,
            template=dict(
                metadata=dict(labels={"app": "external"}),
                spec=dict(pod("job", image), restartPolicy="Never"),
            ),
        ),
    )


def run(args, body=None, env=None, timeout=180):
    return subprocess.run(
        args,
        input=body,
        text=True,
        env=env,
        timeout=timeout,
        stdout=subprocess.PIPE,
        check=True,
    ).stdout.strip()


def experiment(k, image, folder, mode):
    ns = "trial-" + mode
    k("create", "namespace", ns)

    def cmd(*a, body=None):
        return k("-n", ns, *a, body=body)

    def apply(obj):
        cmd("apply", "-f", "-", body=json.dumps(obj))

    def sql(statement):
        return cmd(
            "exec",
            "db",
            "--",
            "psql",
            "-XAtq",
            "-U",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            statement,
        )

    def status():
        return cmd("rollout", "status", "deployment/api", "--timeout=100s")

    pw = base64.b64encode(secrets.token_bytes(24).hex().encode()).decode()
    cmd(
        "create",
        "-f",
        "-",
        body=json.dumps(
            dict(
                apiVersion="v1",
                kind="Secret",
                metadata=dict(name="lab"),
                data=dict(pw=pw),
            )
        ),
    )
    apply(
        dict(
            apiVersion="v1",
            kind="Service",
            metadata=dict(name="db"),
            spec=dict(selector=dict(app="db"), ports=[dict(port=5432)]),
        )
    )
    db = dict(
        name="db",
        image="postgres:16",
        env=[
            dict(
                name="POSTGRES_PASSWORD",
                valueFrom=dict(secretKeyRef=dict(name="lab", key="pw")),
            )
        ],
        readinessProbe={"tcpSocket": {"port": 5432}, "periodSeconds": 2},
    )
    apply(
        dict(
            apiVersion="v1",
            kind="Pod",
            metadata=dict(name="db", labels=dict(app="db")),
            spec=dict(automountServiceAccountToken=False, containers=[db]),
        )
    )
    cmd("wait", "--for=condition=Ready", "pod/db", "--timeout=150s")
    sql(SQL)
    apply(deploy("idle", image))
    status()
    rev = json.loads(cmd("get", "deployment/api", "-o", "json"))["metadata"][
        "annotations"
    ]["deployment.kubernetes.io/revision"]
    current = deploy(mode if mode != "job" else "idle", image)
    current["spec"]["template"]["metadata"]["labels"] = dict(current["spec"]["template"]["metadata"]["labels"], build="next")
    apply(current)
    status()
    if mode == "job":
        apply(job(image))
    for _ in range(40):
        data = json.loads(
            sql(
                """SELECT json_build_object('time',clock_timestamp(),'rows',(SELECT json_agg(json_build_object('pid',pid,'backend_start',backend_start,'client_addr',host(client_addr))) FROM pg_stat_activity WHERE application_name='eg-holder' AND state='idle in transaction'),'free',available())"""
            )
        )
        if data["rows"] and not data["free"]:
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("no blocked baseline")
    (backend,) = data["rows"]
    items = json.loads(cmd("get", "pods,replicasets,deployments,jobs", "-o", "json"))[
        "items"
    ]
    # Retain only attribution fields. Do not archive env, logs or credentials.
    for o in items:
        o["metadata"] = {
            key: v
            for key, v in o["metadata"].items()
            if key
            in (
                "name",
                "uid",
                "namespace",
                "ownerReferences",
                "deletionTimestamp",
                "labels",
            )
        }
        o["spec"] = {"hostNetwork": o.get("spec", {}).get("hostNetwork", False)}
        o["status"] = {
            key: v
            for key, v in o.get("status", {}).items()
            if key in ("phase", "podIP", "startTime")
        }

    def one(kind, label):
        (obj,) = [
            x
            for x in items
            if x["kind"] == kind
            and x["metadata"].get("labels", {}).get("app") == label
            and (kind != "Pod" or not x["metadata"].get("deletionTimestamp"))
        ]
        return obj

    api = one("Pod", "api")
    src = one("Pod", "external") if mode == "job" else api
    (dep,) = [o for o in items if o["kind"] == "Deployment"]
    (rs,) = [x for x in api["metadata"]["ownerReferences"] if x.get("controller")]
    snap = dict(
        backend=backend,
        items=items,
        captured_at=data["time"],
        path="direct"
        if src["status"]["podIP"] == backend["client_addr"]
        else "unknown",
        target=dict(deployment_uid=dep["metadata"]["uid"], replicaset_uid=rs["uid"]),
    )
    result = dict(
        snapshot=snap,
        ownership=resolve(snap),
        baseline_free=data["free"],
        samples=[],
        mode=mode,
    )
    output = folder / (mode + ".json")

    def save():
        output.write_text(json.dumps(result, indent=2))

    save()
    uid = api["metadata"]["uid"]
    pid = int(backend["pid"])
    start = time.monotonic()

    def ms():
        return round(1000 * (time.monotonic() - start))

    def undo():
        cmd("rollout", "undo", "deployment/api", "--to-revision=" + rev)
        result["undo_return_ms"] = ms()
        status()
        result["rollout_status_ms"] = ms()

    with ThreadPoolExecutor(max_workers=1) as pool:
        f = pool.submit(undo)
        while ms() < 135000:
            t = ms()
            row = json.loads(
                sql(
                    f"SELECT json_build_array(EXISTS(SELECT FROM pg_stat_activity WHERE pid={pid} AND application_name='eg-holder'),available())"
                )
            )
            end = ms()
            pods = json.loads(cmd("get", "pods", "-l", "app=api", "-o", "json"))[
                "items"
            ]
            old = next((p for p in pods if p["metadata"]["uid"] == uid), None)
            phase = (
                "gone"
                if not old
                else "terminating"
                if old["metadata"].get("deletionTimestamp")
                else "present"
            )
            result["samples"].append([t, end, *row, ms(), phase])
            save()
            if f.done():
                f.result()
                if phase == "gone" and (
                    (mode != "job" and row == [False, True])
                    or (mode == "job" and ms() - result["rollout_status_ms"] > 5000)
                ):
                    break
            time.sleep(0.15)
        else:
            raise TimeoutError(ns)
    if mode == "job":
        result["cleanup_start_ms"] = ms()
        cmd(
            "delete",
            "job/external",
            "--wait=true",
            "--timeout=60s",
            "--cascade=foreground",
        )
        result["cleanup_probe"] = json.loads(
            sql(
                f"SELECT json_build_array(EXISTS(SELECT FROM pg_stat_activity WHERE pid={pid} AND application_name='eg-holder'),available())"
            )
        )
    result["complete"] = True
    save()
    print(mode, result["ownership"], result["samples"][-1], flush=True)


def main(folder):
    check()
    for cmd in ("kind", "kubectl", "docker"):
        if not shutil.which(cmd):
            raise SystemExit("Missing " + cmd)
    if os.getenv("DOCKER_HOST", "").startswith(("tcp:", "ssh:")):
        raise SystemExit("local Docker required")
    if not run(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]
    ).startswith("unix://"):
        raise SystemExit("local Docker required")
    run(["docker", "info"])
    name = "eg-" + secrets.token_hex(6)
    image = "eg-task:" + name
    folder.mkdir()
    print("Disposable cluster", name, flush=True)
    run(["docker", "build", "-t", image, str(HERE)], timeout=600)
    with tempfile.TemporaryDirectory() as tmp:
        cfg = str(Path(tmp) / "config")
        env = dict(os.environ, KUBECONFIG=cfg, KIND_EXPERIMENTAL_PROVIDER="docker")

        def k(*a, body=None):
            return run(
                ["kubectl", "--kubeconfig", cfg, "--context", "kind-" + name, *a],
                body,
                env,
            )

        try:
            run(
                [
                    "kind",
                    "create",
                    "cluster",
                    "--name",
                    name,
                    "--kubeconfig",
                    cfg,
                    "--wait",
                    "180s",
                ],
                env=env,
                timeout=600,
            )
            run(["kind", "load", "docker-image", image, "--name", name], env=env)
            (folder / "version.json").write_text(k("version", "-o", "json"))
            for mode in ["close", "ignore", "job"]:
                experiment(k, image, folder, mode)
        finally:
            run(["kind", "delete", "cluster", "--name", name], env=env)
            run(["docker", "image", "rm", image])


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--create-disposable-kind":
        raise SystemExit("Expected --create-disposable-kind NEW_DIRECTORY")
    main(Path(sys.argv[2]))
