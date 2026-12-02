
const notesList = document.getElementById("notes-list");
const message = document.getElementById("notes-message");
const form = document.getElementById("new-note");
const titleInput = document.getElementById("note-title");
const contentInput = document.getElementById("note-content");
const tagsInput = document.getElementById("note-tags");
const tagFilter = document.getElementById("tag-filter");
const formHeading = document.getElementById("form-heading");
const cancelButton = document.getElementById("cancel-edit");
const newNoteButton = document.getElementById("new-note-button");
const currentTags = document.getElementById("current-tags");
const addTagSelect = document.getElementById("add-tag-select");
const isPublicInput = document.getElementById("note-is-public");

let editingId = null;

// Shared detection
const onSharedPage = window.location.pathname === "/shared";

//Cached notebook fetcher
let notebooksPromise;

function getNotebooks() {
    if (!notebooksPromise) {
        notebooksPromise = fetch("/api/notebooks").then(async response => {
            const notebooks = await response.json();
            if (!response.ok) {throw new Error(notebooks.error || "Could not load notebooks.");
                              }
            return notebooks;
        });
    } 
    return notebooksPromise;
}

function addNotebookSelector(card, note, notebooks) {
    const label = document.createElement("label");
    label.className = "note-notebook-label";
    label.textContent = "Notebook: ";

    const select = document.createElement("select");
    select.className = "note-notebook-select";
    select.setAttribute("aria-label", `Notebook for ${note.title}`);

    select.add(new Option("Unfiled", ""));
    notebooks.forEach(notebook => {
        select.add(new Option(notebook.name, String(notebook.id)));
    });

    select.value = note.notebook_id == null ? "" : String(note.notebook_id);

    select.addEventListener("change", async () => {
        const previousValue = note.notebook_id == null
            ? ""
            : String(note.notebook_id);

        try {
            const response = await fetch(`/api/notes/${note.id}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    title: note.title,
                    content: note.content,
                    tags: note.tags,
                    is_public: note.is_public,
                    notebook_id: select.value ? Number(select.value) : null
                })
            });

            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.error || "Could not update notebook.");
            }

            await loadNotes();
        } catch (error) {
            message.textContent = error.message;
            select.value = previousValue;
        }
    });

    label.appendChild(select);
    label.addEventListener("click",  (event) => event.stopPropagation());
    card.appendChild(label);
}

// Load saved notes from database
async function loadNotes() {
    try {
        const [response, notebooks] = await Promise.all([
            fetch("/api/notes"),
            onSharedPage ? Promise.resolve([]) : getNotebooks()
        ]);
        
        let notes = await response.json();

        if (!response.ok) {
            throw new Error(notes.error || "Could not load notes.");
        }

        if (onSharedPage) {
            notes = notes.filter(note => !note.is_admin);
        }

        notesList.replaceChildren();
        fillTagFilter(notes);

        if (notes.length === 0) {
            message.textContent = onSharedPage ? "No notes have been shared with you." : "No notes yet. Create one!";
            return;
        }

        message.textContent = "";

        notes.forEach(note => {
            if (tagFilter.value !== "" && !note.tags.includes(tagFilter.value)) return;
            const card = document.createElement("div");
            card.className = "note-card";
            card.onclick = () => window.location.href = `/notes/${note.id}`;

            const title = document.createElement("h3");
            title.textContent = note.title;

            const content = document.createElement("p");
            content.textContent = note.content.length > 250 ? note.content.slice(0, 250) + "..." : note.content;
            
            const tags = document.createElement("p");
            tags.className = "note-tags";
            tags.textContent = note.tags.length ? "Tags: " + note.tags.join(", ") : "";

            const editButton = document.createElement("button");
            editButton.textContent = "Edit";
            editButton.onclick = (event) => { event.stopPropagation(); editNote(note); };

            const deleteButton = document.createElement("button");
            deleteButton.textContent = "Delete";
            deleteButton.onclick = (event) => { event.stopPropagation(); deleteNote(note.id); };

            const downloadButton = document.createElement("button");
            downloadButton.textContent = "Download PDF";
            downloadButton.onclick = (event) => { event.stopPropagation(); downloadNote(note.id); };

            card.append(title, content, tags, editButton, downloadButton);
            if (note.is_admin) {
                card.append(deleteButton);
                if (!onSharedPage) {
                addNotebookSelector(card, note, notebooks);
                }

            } else {
                title.textContent += " (shared with you)";
            }
            notesList.appendChild(card);
        });

    } catch (error) {
        message.textContent = error.message;
    }
}

// Create a new note or save changes
form.addEventListener("submit", async function(event) {
    event.preventDefault();

    const title = titleInput.value.trim();
    const content = contentInput.value;

    if (!title) return;

    const url = editingId === null
        ? "/api/notes"
        : `/api/notes/${editingId}`;

    const method = editingId === null ? "POST" : "PUT";

    try {
        const response = await fetch(url, {
            method: method,
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                title: title,
                content: content,
                tags: tagsInput.value,
                is_public: isPublicInput.checked
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Could not save note.");
        }

        resetForm();
        await loadNotes();

    } catch (error) {
        message.textContent = error.message;
    }
});

// Fill in the form to edit an existing note
function editNote(note) {
    editingId = note.id;

    titleInput.value = note.title;
    contentInput.value = note.content;

    tagsInput.value = note.tags.join(", ");
    isPublicInput.checked = note.is_public;

    formHeading.textContent = "Edit Note";
    cancelButton.hidden = false;

    openForm();

    form.scrollIntoView();
}

// Download a Note
async function downloadNote(id) {
    message.textContent = "";

    let downloadUrl;
    
    try {
        const response = await fetch(`/api/notes/${id}/download`);

        if (!response.ok) {
            let errorMessage = "Cannot export this note.";
            try {
                const result = await response.json();
                errorMessage = result.error || errorMessage;
            } catch {
                //if response does not contain JSON
            }
            throw new Error(errorMessage);
        }

        const pdfBlob = await response.blob();
        downloadUrl = URL.createObjectURL(pdfBlob);
        
        const link = document.createElement("a");
        link.href = downloadUrl;
        link.download = `note-${id}.pdf`;
        document.body.appendChild(link);
        link.click();
        link.remove();
    } catch (error) {
        message.textContent = error.message || "Could not download the PDF.";
    } finally {
        if (downloadUrl) {
            setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
        }
    }
}

// Delete a note
async function deleteNote(id) {
    if (!confirm("Delete this note?")) return;

    try {
        const response = await fetch(`/api/notes/${id}`, {
            method: "DELETE"
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Could not delete note.");
        }

        if (editingId === id) resetForm();

        await loadNotes();

    } catch (error) {
        message.textContent = error.message;
    }
}

// Clear the form
function resetForm() {
    editingId = null;
    form.reset();

    formHeading.textContent = "New Note";
    cancelButton.hidden = true;

    notesList.hidden = false;
    tagFilter.hidden = false;
    form.hidden = true;
    newNoteButton.hidden = false;
}

cancelButton.addEventListener("click", resetForm);

function openForm() {
    form.hidden = false;
    notesList.hidden = true;
    tagFilter.hidden = true;
    newNoteButton.hidden = true;
    showCurrentTags();
    fillAddTagSelect();
}

newNoteButton.addEventListener("click", openForm);

function getTypedTags() {
    return tagsInput.value.split(",").map(tag => tag.trim()).filter(tag => tag);
}

function setTypedTags(tags) {
    tagsInput.value = tags.join(", ");
    showCurrentTags();
}

function showCurrentTags() {
    currentTags.innerHTML = "";
    getTypedTags().forEach(tag => {
        const c = document.createElement("button");
        c.type = "button";
        c.className = "tag-c";
        c.textContent = tag + " X";
        c.onclick = () => setTypedTags(getTypedTags().filter(t => t !== tag));
        currentTags.appendChild(c);
    });
}

async function fillAddTagSelect() {
    const response = await fetch("/api/tags");
    const tags = await response.json();
    if (!response.ok) return;

    addTagSelect.innerHTML = '<option value="">Add Existing Tag</option>';
    tags.forEach(tag => addTagSelect.add(new Option(tag, tag)));
}

addTagSelect.addEventListener("change", () => {
    const tag = addTagSelect.value;
    if (tag && !getTypedTags().includes(tag)) {
        setTypedTags([...getTypedTags(), tag]);
    }
    addTagSelect.value = "";
});

tagsInput.addEventListener("input", showCurrentTags);

if (window.location.hash === "#new-note") openForm();

function fillTagFilter(notes) {
    const choseT = tagFilter.value;
    tagFilter.innerHTML = '<option value="">All Tags</option>';

    const allTags = [];
    notes.forEach(note => {
        note.tags.forEach(tag => {
            if(!allTags.includes(tag)) allTags.push(tag);
        });
    });

    allTags.sort().forEach(tag => {
        const option = document.createElement("option");
        option.value = tag;
        option.textContent = tag;
        tagFilter.appendChild(option);
    });
    if (allTags.includes(choseT)) tagFilter.value = choseT;
}
tagFilter.addEventListener("change", loadNotes);

const urlTag = new URLSearchParams(window.location.search).get("tag");
if (urlTag) tagFilter.add(new Option(urlTag, urlTag, true, true));

const editId = new URLSearchParams(window.location.search).get("edit");
if (editId) {
    history.replaceState(null, "", "/notes");
    fetch(`/api/notes/${editId}`).then(response => response.json()).then(note => { if (note.id) editNote(note); });
}

// Load notes when the page opens
loadNotes();
