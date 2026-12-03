(() => {

    /* ========================================
       Элементы страницы
    ======================================== */

    const dialog = document.getElementById("journal-dialog");
    const form = document.getElementById("journal-form");

    const title = document.getElementById("journal-dialog-title");
    const description = document.getElementById("journal-dialog-description");

    const group = document.getElementById("journal-group");
    const year = document.getElementById("journal-year");
    const subject = document.getElementById("journal-subject");

    const course = document.getElementById("journal-course");
    const semester = document.getElementById("journal-semester");

    const notice = document.getElementById("journal-form-notice");
    const error = document.getElementById("journal-form-error");
    const submit = document.getElementById("journal-submit");

    let originalGroupId = dialog.dataset.originalGroupId;


    /* ========================================
       Фильтрация учебных групп
    ======================================== */

    function filterGroups(selectedId = "") {
        for (const option of group.options) {

            const available =
                !option.value ||
                option.dataset.active === "true" ||
                option.value === originalGroupId;

            option.hidden = !available;
            option.disabled = !available;
        }

        group.value = selectedId;

        if (group.selectedOptions[0]?.disabled) {
            group.value = "";
        }
    }


    /* ========================================
       Фильтрация дисциплин по учебному году
    ======================================== */

    function filterSubjects(selectedId = "") {
        for (const option of subject.options) {

            const available =
                !option.value ||
                option.dataset.yearsId === year.value;

            option.hidden = !available;
            option.disabled = !available;
        }

        subject.value = selectedId;

        if (subject.selectedOptions[0]?.disabled) {
            subject.value = "";
        }
    }

    year.addEventListener("change", () => {
        filterSubjects();
    });


    /* ========================================
       Создание и редактирование журнала
    ======================================== */

    function openDialog(journal = null) {
        const editing = journal !== null;

        originalGroupId = editing
            ? journal.groupId
            : "";

        form.action = editing
            ? `/admin/journals/${journal.id}/update`
            : "/admin/journals/create";

        title.textContent = editing
            ? "Редактирование учебного журнала"
            : "Создание учебного журнала";

        description.textContent = editing
            ? "Измените параметры учебного журнала"
            : "Укажите параметры нового учебного журнала";

        submit.textContent = editing
            ? "Сохранить изменения"
            : "Создать журнал";


        // Учебная группа

        filterGroups(
            editing
                ? journal.groupId
                : dialog.dataset.defaultGroupId
        );


        // Учебный год и дисциплина

        year.value = editing
            ? journal.yearsId
            : dialog.dataset.defaultYearsId;

        filterSubjects(
            editing
                ? journal.subjectId
                : dialog.dataset.defaultSubjectId
        );


        // Курс и семестр

        course.value = editing
            ? journal.courseNumber
            : dialog.dataset.defaultCourseNumber;

        semester.value = editing
            ? journal.semester
            : dialog.dataset.defaultSemester;


        // Информационное сообщение

        notice.textContent = editing
            ? "Изменение группы или дисциплины невозможно, " +
              "если с журналом связаны оценки, посещаемость, " +
              "пользователи или ведомости аттестации."

            : "Новый учебный журнал будет активирован автоматически. " +
              "Студенты и темы определяются выбранной группой и дисциплиной.";

        error.hidden = true;

        dialog.showModal();
    }


    /* ========================================
       Открытие и закрытие диалогового окна
    ======================================== */

    document.getElementById("create-journal-button")
        .addEventListener("click", () => openDialog());

    document.querySelectorAll(".edit-journal-button")
        .forEach(button => {

            button.addEventListener("click", () => {
                openDialog(button.dataset);
            });

        });

    dialog.querySelectorAll("[data-close-dialog]")
        .forEach(button => {

            button.addEventListener("click", () => {
                dialog.close();
            });

        });


    /* ========================================
       Отправка форм
    ======================================== */

    let submitting = false;

    document.querySelectorAll("#journal-form, .journal-action-form")
        .forEach(form => {

            form.addEventListener("submit", event => {

                if (submitting) {
                    event.preventDefault();

                    return;
                }

                if (
                    form.dataset.confirm &&
                    !window.confirm(form.dataset.confirm)
                ) {
                    event.preventDefault();

                    return;
                }

                submitting = true;

                form.querySelectorAll('button[type="submit"]')
                    .forEach(button => {
                        button.disabled = true;
                    });

            });

        });


    /* ========================================
       Восстановление страницы
    ======================================== */

    window.addEventListener("pageshow", event => {

        if (event.persisted) {
            window.location.reload();
        }

    });


    /* ========================================
       Первоначальное состояние
    ======================================== */

    filterGroups(group.value);

    filterSubjects(subject.value);

    if (dialog.dataset.open === "true") {
        dialog.showModal();
    }

})();