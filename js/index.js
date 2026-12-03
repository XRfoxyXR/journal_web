(() => {
    const form = document.getElementById("dashboard-filter-form");

    const yearFilter = document.getElementById("year-filter");

    const updated = document.getElementById("dashboard-update-time");


    // Автоматическое применение фильтра

    yearFilter.addEventListener("change", () => {
        form.requestSubmit();
    });


    // Время обновления в часовом поясе браузера

    if (updated.dataset.updatedAt) {
        const date = new Date(updated.dataset.updatedAt);

        if (!Number.isNaN(date.getTime())) {
            updated.textContent = `Обновлено в ${date.toLocaleTimeString("ru-RU", {
                hour: "2-digit",
                minute: "2-digit"
            })}`;
        }
    }

})();