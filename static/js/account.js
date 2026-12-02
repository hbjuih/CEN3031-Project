const deleteButton = document.getElementById("delete-account-btn")
const deleteDeletion = document.getElementById("deletion")
const cancelDelete = document.getElementById("cancel-delete")
const confirmDelete = document.getElementById("confirm-delete")

// Delete account button functionality

if (deleteButton && deleteDeletion && cancelDelete && confirmDelete) {
    deleteButton.addEventListener("click", () => {deleteDeletion.hidden = false;});
    
    cancelDelete.addEventListener("click", () => {deleteDeletion.hidden = true;});
    
    deleteDeletion.addEventListener("click", (e) => {
        if (e.target === deleteDeletion) {
            deleteDeletion.hidden = true;
        }
    });
    
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && !deleteDeletion.hidden) {
            deleteDeletion.hidden = true;
        }
    });
    
    confirmDelete.addEventListener("click", () => {
        // In the future, this will send a request to the backend to delete the account, not available yet
        deleteDeletion.hidden = true;
    });
}