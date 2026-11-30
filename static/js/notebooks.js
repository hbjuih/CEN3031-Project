const notebookForm = document.getElementById("notebook-form");
const notebookNameInput = document.getElementById("notebook-name");
const notebookMessage = document.getElementById("notebook-message");
const notebookList = document.getElementById("notebook-list");
const notebookView = document.getElementById("notebook-view");
const selectedNotebookName = document.getElementById("selected-notebook-name");
const notebookNotesMessage = document.getElementById("notebook-notes-message");
const notebookNotesList = document.getElementById("notebook-notes-list");
const unfiledNotesList = document.getElementById("unfiled-notes-list");

async function api(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: {
            ...(options.body ? { "Content-Type": "application/json" } : {}),
            ...options.headers,
        },
    });

    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Request failed.");
    return data;
}

function addNoteCard(container, note, notebooks) {
    const card = document.createElement("article");
    card.className = "notebook-note";

    const title = document.createElement("h3");
    title.textContent = note.title;

    const content = document.createElement("p");
    content.textContent = (note.content || "").slice(0, 250);

    const select = document.createElement("select");
    select.setAttribute("aria-label", `Notebook for ${note.title}`);

    const unfiledOption = new Option("Unfiled", "");
    select.add(unfiledOption);

    notebooks.forEach(notebook => {
        select.add(new Option(notebook.name, String(notebook.id)));
    });

    select.value = note.notebook_id == null ? "" : String(note.notebook_id);

    select.addEventListener("change", async () => {
        try {
            await api(`/api/notes/${note.id}`, {
                method: "PUT",
                body: JSON.stringify({
                    title: note.title,
                    content: note.content,
                    is_public: note.is_public,
                    notebook_id: select.value ? Number(select.value) : null,
                }),
            });
            await loadPage();
        } catch (error) {
            notebookMessage.textContent = error.message;
            select.value = note.notebook_id == null ? "" : String(note.notebook_id);
        }
    });

    card.append(title, content, select);
    container.appendChild(card);
}

async function loadPage(selectedId = null) {
    try {
        const [notebooks, unfiledNotes] = await Promise.all([
            api("/api/notebooks"),
            api("/api/notes/unfiled"),
        ]);

        notebookList.replaceChildren();
        unfiledNotesList.replaceChildren();

        notebooks.forEach(notebook => {
            const button = document.createElement("button");
            button.type = "button";
            button.textContent = notebook.name;
            button.addEventListener("click", () => loadPage(notebook.id));
            notebookList.appendChild(button);
        });

        unfiledNotes.forEach(note =>
            addNoteCard(unfiledNotesList, note, notebooks)
        );

        if (selectedId !== null) {
            const result = await api(`/api/notebooks/${selectedId}`);
            notebookView.hidden = false;
            selectedNotebookName.textContent = result.notebook.name;
            notebookNotesList.replaceChildren();
            notebookNotesMessage.textContent =
                result.notes.length ? "" : "No notes in this notebook yet.";

            result.notes.forEach(note =>
                addNoteCard(notebookNotesList, note, notebooks)
            );
        } else {
            notebookView.hidden = true;
        }

        notebookMessage.textContent = "";
    } catch (error) {
        notebookMessage.textContent = error.message;
    }
}

notebookForm.addEventListener("submit", async event => {
    event.preventDefault();

    try {
        await api("/api/notebooks", {
            method: "POST",
            body: JSON.stringify({ name: notebookNameInput.value.trim() }),
        });
        notebookNameInput.value = "";
        await loadPage();
    } catch (error) {
        notebookMessage.textContent = error.message;
    }
});

loadPage();
