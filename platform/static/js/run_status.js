(() => {
    const panel = document.querySelector("[data-run-status-url]");
    if (!panel) return;
    const error = panel.querySelector("[data-run-status-error]");
    const terminal = new Set(["COMPLETED", "ERROR", "CANCELLED"]);
    const update = async () => {
        try {
            const response = await fetch(panel.dataset.runStatusUrl, {credentials: "same-origin"});
            if (!response.ok) throw new Error("status request failed");
            const status = await response.json();
            if (error) error.textContent = "";
            panel.querySelector("[data-execution-state]").textContent = status.execution_state;
            panel.querySelector("[data-test-outcome]").textContent = status.test_outcome || "—";
            panel.querySelector("[data-progress]").textContent = `${status.progress.finished}/${status.progress.total}`;
            panel.querySelector("[data-terminal-reason]").textContent = status.terminal_reason ? `Neden: ${status.terminal_reason}` : "";
            if (terminal.has(status.execution_state)) window.clearInterval(timer);
        } catch {
            if (error) error.textContent = "Durum güncellenemedi; yeniden denenecek.";
        }
    };
    const timer = window.setInterval(update, 2000);
    update();
})();
