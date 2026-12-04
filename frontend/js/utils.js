/**
 * Shared UI utilities for AirLink dashboard.
 */

export function escapeHtml(str) {
    if (!str) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

export function setStatus(msg, isSpinning = false) {
    const statusEl = document.getElementById("globalStatus");
    const spinnerEl = document.getElementById("globalSpinner");
    if (statusEl) statusEl.textContent = msg;
    if (spinnerEl) spinnerEl.style.display = isSpinning ? "inline-block" : "none";
}

export function closeModal(id) {
    const modal = document.getElementById(id);
    if (modal) modal.classList.remove("open");
}

