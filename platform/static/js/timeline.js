(() => {
    const kind = document.querySelector("[data-timeline-kind]");
    const delivery = document.querySelector("[data-timeline-delivery]");
    if (!kind || !delivery) return;
    const filter = () => document.querySelectorAll("[data-timeline-entry]").forEach((entry) => {
        const visible = (!kind.value || entry.dataset.kind === kind.value)
            && (!delivery.value || entry.dataset.delivery.includes(delivery.value));
        entry.hidden = !visible;
    });
    kind.addEventListener("change", filter);
    delivery.addEventListener("input", filter);
})();
