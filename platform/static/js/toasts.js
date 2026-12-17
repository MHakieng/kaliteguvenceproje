(() => {
    const dismiss = (toast) => {
        toast.style.animation = "toast-out .2s ease forwards";
        window.setTimeout(() => toast.remove(), 200);
    };

    document.querySelectorAll(".messages li").forEach((toast) => {
        toast.querySelector(".toast-close")?.addEventListener("click", () => dismiss(toast));
        if (!toast.classList.contains("error")) {
            window.setTimeout(() => dismiss(toast), 4600);
        }
    });
})();
