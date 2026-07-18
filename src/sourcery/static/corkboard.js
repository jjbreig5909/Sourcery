const board = document.querySelector("[data-corkboard-id]");

async function request(url, { method = "GET", body } = {}) {
  const response = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json", Accept: "application/json" } : { Accept: "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const payload = await response.json();
  if (!response.ok) {
    const error = new Error(payload.detail || "The Corkboard write failed");
    error.status = response.status;
    throw error;
  }
  return payload;
}

if (board) {
  const boardId = board.dataset.corkboardId;
  const cards = [...board.querySelectorAll("[data-card-id]")];
  const lines = [...board.querySelectorAll("[data-edge-line]")];
  const edgeHandles = [...board.querySelectorAll(".edge-handle[data-edge-id]")];
  const status = document.querySelector("[data-board-status]");
  const connectStart = document.querySelector("[data-connect-start]");
  const connectCancel = document.querySelector("[data-connect-cancel]");
  const connectGuidance = document.querySelector("[data-connect-guidance]");
  const connectionForm = document.querySelector("[data-connection-form]");
  const sourceLabel = connectionForm.querySelector("[data-source-label]");
  const targetLabel = connectionForm.querySelector("[data-target-label]");
  let connecting = false;
  let sourceCard = null;
  let targetCard = null;

  const clamp = (value) => Math.max(0, Math.min(100, value));
  const cardName = (card) => card.querySelector("h2")?.textContent.trim() || card.dataset.cardId;
  const setStatus = (message, state = "") => {
    status.textContent = message;
    if (state) status.dataset.state = state;
    else status.removeAttribute("data-state");
  };

  const setCardPosition = (card, x, y) => {
    const nextX = clamp(x);
    const nextY = clamp(y);
    card.dataset.cardX = String(nextX);
    card.dataset.cardY = String(nextY);
    card.style.setProperty("--x", `${nextX}%`);
    card.style.setProperty("--y", `${nextY}%`);
    drawEdges();
  };

  const cardCoordinates = (cardId) => {
    const card = cards.find((item) => item.dataset.cardId === cardId);
    if (!card) return null;
    return { x: Number(card.dataset.cardX), y: Number(card.dataset.cardY) };
  };

  function drawEdges() {
    lines.forEach((line) => {
      const source = cardCoordinates(line.dataset.sourceCardId);
      const target = cardCoordinates(line.dataset.targetCardId);
      if (!source || !target) return;
      line.setAttribute("x1", source.x);
      line.setAttribute("y1", source.y);
      line.setAttribute("x2", target.x);
      line.setAttribute("y2", target.y);
    });
    edgeHandles.forEach((handle) => {
      const source = cardCoordinates(handle.dataset.sourceCardId);
      const target = cardCoordinates(handle.dataset.targetCardId);
      if (!source || !target) return;
      handle.style.left = `${(source.x + target.x) / 2}%`;
      handle.style.top = `${(source.y + target.y) / 2}%`;
    });
  }

  const persistPosition = async (card) => {
    const x = Math.round(Number(card.dataset.cardX));
    const y = Math.round(Number(card.dataset.cardY));
    const storedX = Number(card.dataset.storedX);
    const storedY = Number(card.dataset.storedY);
    if (x === storedX && y === storedY) return;

    card.toggleAttribute("data-saving", true);
    try {
      const payload = await request(`/api/corkboards/${encodeURIComponent(boardId)}/cards/${encodeURIComponent(card.dataset.cardId)}`, {
        method: "PATCH",
        body: { x, y },
      });
      card.dataset.storedX = String(payload.card.x);
      card.dataset.storedY = String(payload.card.y);
      setCardPosition(card, payload.card.x, payload.card.y);
      setStatus(`Saved ${cardName(card)} at ${payload.card.x}, ${payload.card.y}.`);
    } catch (error) {
      setCardPosition(card, storedX, storedY);
      card.toggleAttribute("data-failed", true);
      setTimeout(() => card.removeAttribute("data-failed"), 650);
      setStatus(`${error.message} The card returned to its last saved position.`, "error");
    } finally {
      card.removeAttribute("data-saving");
    }
  };

  const resetConnection = () => {
    connecting = false;
    sourceCard = null;
    targetCard = null;
    cards.forEach((card) => card.removeAttribute("data-selected"));
    connectStart.hidden = false;
    connectCancel.hidden = true;
    connectionForm.hidden = true;
    connectionForm.reset();
    sourceLabel.textContent = "First card";
    targetLabel.textContent = "Second card";
    connectGuidance.textContent = "Select two evidence cards to draw a red-string hypothesis.";
  };

  const chooseConnectionCard = (card) => {
    if (!connecting) return;
    if (!sourceCard) {
      sourceCard = card;
      card.toggleAttribute("data-selected", true);
      sourceLabel.textContent = cardName(card);
      connectGuidance.textContent = "Now select a different card.";
      return;
    }
    if (card === sourceCard) {
      setStatus("Choose a different second card.", "error");
      return;
    }
    if (targetCard) targetCard.removeAttribute("data-selected");
    targetCard = card;
    card.toggleAttribute("data-selected", true);
    targetLabel.textContent = cardName(card);
    connectionForm.hidden = false;
    connectionForm.elements.relationship.focus();
    connectGuidance.textContent = "Describe the relationship as a hypothesis, then draw the string.";
  };

  cards.forEach((card) => {
    card.dataset.storedX = card.dataset.cardX;
    card.dataset.storedY = card.dataset.cardY;
    let drag = null;

    card.addEventListener("pointerdown", (event) => {
      if (connecting || event.target.closest("a, button, input, textarea, select") || window.matchMedia("(max-width: 760px)").matches) return;
      drag = {
        pointerId: event.pointerId,
        startClientX: event.clientX,
        startClientY: event.clientY,
        startX: Number(card.dataset.cardX),
        startY: Number(card.dataset.cardY),
      };
      card.setPointerCapture(event.pointerId);
      card.style.cursor = "grabbing";
      event.preventDefault();
    });

    card.addEventListener("pointermove", (event) => {
      if (!drag || event.pointerId !== drag.pointerId) return;
      const rect = board.getBoundingClientRect();
      setCardPosition(
        card,
        drag.startX + ((event.clientX - drag.startClientX) / rect.width) * 100,
        drag.startY + ((event.clientY - drag.startClientY) / rect.height) * 100,
      );
    });

    const finishDrag = (event) => {
      if (!drag || event.pointerId !== drag.pointerId) return;
      drag = null;
      card.style.removeProperty("cursor");
      persistPosition(card);
    };
    card.addEventListener("pointerup", finishDrag);
    card.addEventListener("pointercancel", finishDrag);

    card.addEventListener("click", (event) => {
      if (event.target.closest("a, button, input, textarea, select")) return;
      chooseConnectionCard(card);
    });

    card.addEventListener("keydown", (event) => {
      if (event.target.closest("a, button, input, textarea, select")) return;
      if (connecting && (event.key === "Enter" || event.key === " ")) {
        event.preventDefault();
        chooseConnectionCard(card);
        return;
      }
      const deltas = {
        ArrowLeft: [-1, 0],
        ArrowRight: [1, 0],
        ArrowUp: [0, -1],
        ArrowDown: [0, 1],
      };
      if (!deltas[event.key]) return;
      event.preventDefault();
      const scale = event.shiftKey ? 5 : 1;
      setCardPosition(
        card,
        Number(card.dataset.cardX) + deltas[event.key][0] * scale,
        Number(card.dataset.cardY) + deltas[event.key][1] * scale,
      );
    });

    card.addEventListener("keyup", (event) => {
      if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(event.key)) persistPosition(card);
    });
  });

  connectStart.addEventListener("click", () => {
    connecting = true;
    connectStart.hidden = true;
    connectCancel.hidden = false;
    connectGuidance.textContent = "Select the first card. Press Enter or Space when using the keyboard.";
    cards[0]?.focus();
  });
  connectCancel.addEventListener("click", resetConnection);

  connectionForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!sourceCard || !targetCard) return;
    const submit = connectionForm.querySelector("button[type=submit]");
    submit.disabled = true;
    try {
      await request(`/api/corkboards/${encodeURIComponent(boardId)}/edges`, {
        method: "POST",
        body: {
          source_card_id: sourceCard.dataset.cardId,
          target_card_id: targetCard.dataset.cardId,
          relationship: connectionForm.elements.relationship.value,
        },
      });
      setStatus("Hypothesis connected. Reloading the canonical board.");
      window.location.reload();
    } catch (error) {
      setStatus(error.message, "error");
      submit.disabled = false;
    }
  });

  edgeHandles.forEach((handle) => {
    handle.addEventListener("click", () => {
      const proof = document.getElementById(handle.getAttribute("aria-controls"));
      proof?.scrollIntoView({ behavior: "smooth", block: "start" });
      proof?.focus({ preventScroll: true });
    });
  });

  document.querySelectorAll("[data-pull-form]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const queries = form.elements.queries.value.split("\n").map((query) => query.trim()).filter(Boolean).slice(0, 5);
      if (!queries.length) {
        setStatus("Enter at least one search query.", "error");
        return;
      }
      const submit = form.querySelector("button[type=submit]");
      submit.disabled = true;
      try {
        const payload = await request(`/api/corkboards/${encodeURIComponent(boardId)}/edges/${encodeURIComponent(form.dataset.edgeId)}/pulls`, {
          method: "POST",
          body: {
            question: form.elements.question.value,
            queries,
            limit: Number(form.elements.limit.value),
          },
        });
        const count = payload.pull.result_page_ids.length;
        setStatus(`Pull complete: ${count} exact Page${count === 1 ? "" : "s"} recorded. Reloading the receipt.`);
        window.location.reload();
      } catch (error) {
        setStatus(error.message, "error");
        submit.disabled = false;
      }
    });
  });

  document.addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-edge-decision]");
    if (!form) return;
    event.preventDefault();
    const body = {
      outcome: form.dataset.decisionMode === "reject" ? "rejected" : "accepted",
      reviewer: "Jeff",
      decision_note: form.elements.decision_note.value,
    };
    if (form.dataset.decisionMode === "edit") {
      Object.assign(body, {
        relationship: form.elements.relationship.value,
        status: form.elements.status.value,
        rationale: form.elements.rationale.value,
        inference: form.elements.inference.value,
      });
    }
    const controls = [...form.elements];
    controls.forEach((control) => { control.disabled = true; });
    try {
      await request(
        `/api/corkboards/${encodeURIComponent(boardId)}/edges/${encodeURIComponent(form.dataset.edgeId)}` +
          `/proposals/${encodeURIComponent(form.dataset.proposalId)}/decisions`,
        { method: "POST", body },
      );
      setStatus(`${body.outcome === "accepted" ? "Proposal accepted" : "Proposal rejected"}. Reloading canonical review history.`);
      window.location.reload();
    } catch (error) {
      controls.forEach((control) => { control.disabled = false; });
      const guidance = error.status === 409 ? `${error.message} Review the current edge before submitting a replacement.` : error.message;
      setStatus(guidance, "error");
    }
  });

  drawEdges();
  window.addEventListener("resize", drawEdges);
}
