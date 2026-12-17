(() => {
    document.querySelectorAll("[data-modal-open]").forEach((button) => {
        button.addEventListener("click", () => document.getElementById(button.dataset.modalOpen)?.showModal());
    });
    document.querySelectorAll("[data-modal-close]").forEach((button) => {
        button.addEventListener("click", () => button.closest("dialog")?.close());
    });
    document.querySelectorAll("dialog[data-form-modal]").forEach((modal) => {
        if (modal.dataset.openOnLoad !== undefined) modal.showModal();
        modal.addEventListener("click", (event) => {
            if (event.target === modal) modal.close();
        });
    });
})();
