const pinPanel = document.querySelector("[data-corkboard-pin]");

function errorMessage(payload, fallback) {
  return payload?.detail || fallback;
}

async function readJson(response) {
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) return null;
  return response.json();
}

if (pinPanel) {
  const caseId = pinPanel.dataset.caseId;
  const pageId = pinPanel.dataset.pinPage;
  const select = pinPanel.querySelector("[data-corkboard-select]");
  const submit = pinPanel.querySelector("[data-corkboard-submit]");
  const status = pinPanel.querySelector("[data-corkboard-status]");

  const showError = (message) => {
    status.dataset.state = "error";
    status.textContent = `${message} Try again or ask an agent to check Sourcery.`;
  };

  const loadBoards = async () => {
    try {
      const response = await fetch(`/api/cases/${encodeURIComponent(caseId)}/corkboards`, {
        headers: { Accept: "application/json" },
      });
      const payload = await readJson(response);
      if (!response.ok) throw new Error(errorMessage(payload, "Corkboards could not be loaded."));

      select.replaceChildren();
      const boards = payload?.corkboards || [];
      if (!boards.length) {
        select.append(new Option("No Corkboards yet", ""));
        status.textContent = "Ask an agent to create a Corkboard for this Case.";
        return;
      }

      boards.forEach((board) => select.append(new Option(board.name, board.id)));
      select.disabled = false;
      submit.disabled = false;
      status.textContent = `${boards.length} Corkboard${boards.length === 1 ? "" : "s"} available.`;
    } catch (error) {
      select.replaceChildren(new Option("Corkboards unavailable", ""));
      showError(error.message);
    }
  };

  submit.addEventListener("click", async () => {
    const corkboardId = select.value;
    if (!corkboardId) return;

    submit.disabled = true;
    select.disabled = true;
    status.removeAttribute("data-state");
    status.textContent = "Pinning exact page…";
    try {
      const response = await fetch(`/api/corkboards/${encodeURIComponent(corkboardId)}/pins`, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ page_id: pageId, x: 10, y: 10 }),
      });
      const payload = await readJson(response);
      if (!response.ok) throw new Error(errorMessage(payload, "The page could not be pinned."));

      status.replaceChildren("Pinned — ");
      const link = document.createElement("a");
      link.href = `/corkboard/${encodeURIComponent(corkboardId)}`;
      link.textContent = "open Corkboard";
      status.append(link);
      submit.textContent = "Pinned";
    } catch (error) {
      showError(error.message);
      select.disabled = false;
      submit.disabled = false;
    }
  });

  loadBoards();
}
