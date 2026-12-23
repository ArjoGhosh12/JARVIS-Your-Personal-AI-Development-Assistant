
import psutil

from core.developer.server_manager import server_manager


def monitor_services():

    results = []

    for service in server_manager.status():

        service["cpu_percent"] = None
        service["memory_mb"] = None

        if service["running"]:

            try:

                process = psutil.Process(
                    service["pid"]
                )

                processes = [
                    process,
                    *process.children(recursive=True)
                ]

                memory = 0
                cpu = 0

                for item in processes:

                    try:

                        memory += item.memory_info().rss
                        cpu += item.cpu_percent(interval=0.1)

                    except psutil.NoSuchProcess:
                        continue

                service["cpu_percent"] = round(cpu, 2)

                service["memory_mb"] = round(
                    memory / (1024 ** 2),
                    2
                )

            except (
                psutil.NoSuchProcess,
                psutil.AccessDenied
            ):
                pass

        results.append(service)

    return results


def system_resources():

    memory = psutil.virtual_memory()

    return {
        "cpu_percent": psutil.cpu_percent(interval=0.5),
        "ram_percent": memory.percent,
        "ram_used_gb": round(
            memory.used / (1024 ** 3),
            2
        ),
        "ram_available_gb": round(
            memory.available / (1024 ** 3),
            2
        ),
        "logical_cores": psutil.cpu_count(),
        "physical_cores": psutil.cpu_count(logical=False)
    }
