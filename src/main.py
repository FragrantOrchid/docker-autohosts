import docker
import logging
import fcntl
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

HOSTS_FILE = Path("/etc/hosts")
COMMENT_BEGIN = "# BEGIN DOCKER-AUTOHOSTS DON'T CHANGE"
COMMENT_END = "# END DOCKER-AUTOHOSTS"

def get_docker_map() -> list[dict[str, list[str]]]:
    client = docker.from_env()
    result: list[dict[str, list[str]]] = []
    for container in client.containers.list(filters={'status': 'running'}):
        name = container.name.removeprefix("/")
        for net_name, net_config in container.attrs["NetworkSettings"]["Networks"].items():
            if net_name in ("host", "none") or net_config["IPAddress"] == "":
                continue
            result.append({
                net_config["IPAddress"] : [".".join([name, net_name, "docker"])]
            })
            if len(container.attrs["NetworkSettings"]["Networks"]) == 1:
                result[-1][net_config["IPAddress"]].append(".".join([name, "docker"]))
    return result

def update_hosts(hosts: list[dict[str, list[str]]]) -> None:
    HOSTS_FILE.touch(exist_ok=True)
    with open(HOSTS_FILE, "r+") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        f.seek(0)
        content = f.read()

        begin_idx = content.find(COMMENT_BEGIN)
        end_idx = content.find(COMMENT_END)
        if begin_idx == -1 or end_idx == -1:
            if content and content[-1] == "\n" or not content:
                content += f"{COMMENT_BEGIN}{COMMENT_END}"
            else:
                content += f"\n{COMMENT_BEGIN}{COMMENT_END}"
            begin_idx = content.find(COMMENT_BEGIN)
            end_idx = content.find(COMMENT_END)

        lines = []
        for entry in hosts:
            for ip, domains in entry.items():
                lines.append(f"{ip}\t{'\t'.join(domains)}")
        lines = "\n" if not lines else f"\n{'\n'.join(lines)}\n"
        
        content = content[:begin_idx + len(COMMENT_BEGIN)] + lines + content[end_idx:]

        f.seek(0)
        f.write(content)
        f.truncate()
        fcntl.flock(f.fileno(), fcntl.LOCK_UN)

if __name__ == "__main__":
    
    def update():
        hosts = get_docker_map()
        update_hosts(hosts)
    
    logger.info("docker-autohosts started, watching Docker events…")
    client = docker.from_env()
    logger.info("initial hosts sync")
    update()

    try:
        for event in client.events(decode=True):
            if event.get("Type") != "container":
                continue
            action = event.get("Action") or event.get("status", "")
            actor = event.get("Actor", {})
            attrs = actor.get("Attributes", {})
            container_name = attrs.get("name", actor.get("ID", "unknown"))
            relevant = {"start", "stop", "die", "kill", "pause", "unpause",
                        "create", "destroy", "rename", "update",
                        "connect", "disconnect",
                        "health_status"}
            if action.lower() not in relevant:
                continue
            logger.info("event: %s container=%s", action, container_name)
            update()
    except Exception:
        logger.exception("fatal error")
    finally:
        update_hosts([])

