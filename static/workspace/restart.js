(() => {
  const button = document.getElementById("restartOrion");
  const dialog = document.getElementById("restartDialog");
  const label = button.textContent;
  async function restart(secret) {
    if (button.disabled) return;
    button.disabled = true;
    button.textContent = "Restarting...";
    try {
      const response = await fetch("/api/workspace/restart", {
        method: "POST", redirect: "error", cache: "no-store",
        headers: {"X-Memory-Key": secret}
      });
      if (!response.ok) {
        if (response.status === 401) throw Error("Check your local memory key.");
        throw Error((await response.json()).detail || "Restart unavailable.");
      }
      const previous = (await response.json()).instance;
      const deadline = Date.now() + 90000;
      while (Date.now() < deadline) {
        await new Promise(resolve => setTimeout(resolve, 1000));
        try {
          const health = await fetch("/health", {cache:"no-store",signal:AbortSignal.timeout(2000)});
          if (!health.ok) continue;
          const next = await health.json();
          if (next.status === "online" && next.instance && next.instance !== previous) {
            if (dialog) location.reload();
            else await refresh();
            return;
          }
        } catch { /* The server is offline during restart. */ }
      }
      throw Error("ORION did not reconnect. Check logs/island.log.");
    } catch (error) {
      alert(error.message);
    } finally {
      button.disabled = false;
      button.textContent = label;
    }
  }
  if (dialog) {
    const input = document.getElementById("restartKey");
    button.onclick = () => dialog.showModal();
    document.getElementById("restartCancel").onclick = () => dialog.close();
    dialog.onclose = () => { input.value = ""; };
    document.getElementById("restartForm").onsubmit = event => {
      event.preventDefault();
      const secret = input.value;
      dialog.close();
      restart(secret);
    };
  } else {
    button.onclick = () => {
      if (confirm("Restart ORION, voice and the island? Active tasks may be interrupted.")) restart(key);
    };
  }
})();
