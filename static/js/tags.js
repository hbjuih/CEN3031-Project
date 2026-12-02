const tagsList = document.getElementById("tags-list");
const tagsMessage = document.getElementById("tags-msg");
const addTagForm = document.getElementById("add-tag-form");
const newTagInput = document.getElementById("new-tag");

// Load Tags
async function loadTags() {
    try {
        const response = await fetch("/api/tags");
        const allTags = await response.json();
        if (!response.ok) {
            throw new Error(allTags.error || "Could not load tags.");
        }
        tagsList.innerHTML = "";
        if (allTags.length === 0) {
            tagsMessage.textContent = "No tags yet. Create one!";
            return;
        }

        tagsMessage.textContent = "";

        allTags.forEach(tag => {
            const row = document.createElement("div");
            row.className = "tag-row";

            const link = document.createElement("a");
            link.textContent = tag;
            link.href = "/notes?tag=" + encodeURIComponent(tag);

            const deleteButton = document.createElement("button");
            deleteButton.textContent = "Delete";
            deleteButton.onclick = () => deleteTag(tag);

            row.append(link, deleteButton);
            tagsList.appendChild(row);
        });
    } catch (error) {
        tagsMessage.textContent = error.message;
    }
}

// Delete Tag
async function deleteTag(tag) {
    if (!confirm(`Delete the tag "${tag}"?`)) return;
    
    try {
        const response = await fetch("/api/tags/" + encodeURIComponent(tag), { method: "DELETE"});

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Could not delete tag.");
        }
        await loadTags();
    } catch (error) {
        tagsMessage.textContent = error.message;
    }
}

// Tag Submit
addTagForm.addEventListener("submit", async function(event){
    event.preventDefault();

    try {
        const response = await fetch("/api/tags", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({ tag: newTagInput.value})
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Could not add tag.");
        }

        addTagForm.reset();
        await loadTags();
    } catch (error) {
        tagsMessage.textContent = error.message;
    }
});

loadTags();