/**
 * ChronoKeep - Frontend Scripts
 * Handles theme toggling, live table filtering, and the renewal modal dialog.
 */

document.addEventListener("DOMContentLoaded", () => {
  // -----------------------------------------------------------
  // 1. Dark / Light Theme Toggle
  // -----------------------------------------------------------
  const rootElement = document.documentElement;
  const themeToggleButton = document.getElementById("themeToggle");
  const storedTheme = localStorage.getItem("chronokeep-theme");

  // Apply stored theme if available
  if (storedTheme === "light" || storedTheme === "dark") {
    rootElement.dataset.theme = storedTheme;
  }

  // Update theme toggle icon based on active theme
  function updateThemeIcon() {
    if (themeToggleButton) {
      themeToggleButton.textContent = rootElement.dataset.theme === "light" ? "🌙" : "☀️";
      themeToggleButton.title = rootElement.dataset.theme === "light" ? "Switch to dark mode" : "Switch to light mode";
    }
  }

  updateThemeIcon();

  if (themeToggleButton) {
    themeToggleButton.addEventListener("click", () => {
      const nextTheme = rootElement.dataset.theme === "dark" ? "light" : "dark";
      rootElement.dataset.theme = nextTheme;
      localStorage.setItem("chronokeep-theme", nextTheme);
      updateThemeIcon();
    });
  }

  // -----------------------------------------------------------
  // 2. Document Search & Status Filtering
  // -----------------------------------------------------------
  const searchInput = document.getElementById("documentSearch");
  const statusFilterSelect = document.getElementById("statusFilter");
  const documentsTable = document.getElementById("documentsTable");
  const noResultsNotice = document.getElementById("noSearchResults");

  function applyFilters() {
    if (!documentsTable) return;

    const searchTerm = (searchInput?.value || "").toLowerCase().trim();
    const selectedStatus = statusFilterSelect?.value || "";
    const tableRows = documentsTable.querySelectorAll("tbody tr");

    let visibleRowCount = 0;

    tableRows.forEach((row) => {
      const rowSearchData = (row.dataset.search || "").toLowerCase();
      const rowStatusData = row.dataset.status || "";

      const matchesSearch = !searchTerm || rowSearchData.includes(searchTerm);
      const matchesStatus = !selectedStatus || rowStatusData === selectedStatus;

      const isVisible = matchesSearch && matchesStatus;
      row.classList.toggle("hidden", !isVisible);

      if (isVisible) {
        visibleRowCount++;
      }
    });

    // Toggle 'no search results' feedback
    if (noResultsNotice) {
      noResultsNotice.classList.toggle("hidden", visibleRowCount > 0);
    }
  }

  if (searchInput) {
    searchInput.addEventListener("input", applyFilters);
  }

  if (statusFilterSelect) {
    statusFilterSelect.addEventListener("change", applyFilters);
  }

  // -----------------------------------------------------------
  // 3. Document Renewal Modal Dialog
  // -----------------------------------------------------------
  const renewModal = document.getElementById("renewModal");
  const closeRenewButton = document.getElementById("closeRenew");
  const renewForm = document.getElementById("renewForm");
  const renewDocName = document.getElementById("renewDocumentName");
  const newExpiryInput = renewForm?.querySelector('input[name="new_expiry_date"]');

  function openRenewModal(documentId, documentTitle, currentExpiry) {
    if (!renewModal || !renewForm) return;

    renewForm.action = `/documents/${documentId}/renew`;
    if (renewDocName) {
      renewDocName.textContent = documentTitle || "Selected document";
    }

    // Set the minimum selectable date to the day after current expiry
    if (newExpiryInput && currentExpiry) {
      newExpiryInput.min = currentExpiry;
      newExpiryInput.value = "";
    }

    renewModal.classList.remove("hidden");
    newExpiryInput?.focus();
  }

  function closeRenewModal() {
    if (renewModal) {
      renewModal.classList.add("hidden");
    }
  }

  // Attach click listener to all renewal buttons
  document.querySelectorAll(".renew-trigger").forEach((button) => {
    button.addEventListener("click", () => {
      const docId = button.dataset.id;
      const docTitle = button.dataset.title;
      const docExpiry = button.dataset.expiry;
      openRenewModal(docId, docTitle, docExpiry);
    });
  });

  if (closeRenewButton) {
    closeRenewButton.addEventListener("click", closeRenewModal);
  }

  if (renewModal) {
    // Close when clicking outside modal panel
    renewModal.addEventListener("click", (event) => {
      if (event.target === renewModal) {
        closeRenewModal();
      }
    });
  }

  // Close modal on Escape key press
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && renewModal && !renewModal.classList.contains("hidden")) {
      closeRenewModal();
    }
  });
});
