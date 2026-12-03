/* ========================================
   Возвращение на предыдущую страницу
======================================== */

const errorBackButton = document.getElementById(
    "error-back"
);

if (errorBackButton) {

    errorBackButton.addEventListener("click", () => {

        if (window.history.length > 1) {
            window.history.back();

        } else {
            window.location.replace("/");
        }

    });

}