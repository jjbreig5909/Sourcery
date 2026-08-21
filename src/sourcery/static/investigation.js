const text = (form, name) => {
  const field = form.elements.namedItem(name);
  return typeof field?.value === "string" ? field.value.trim() : "";
};

const required = (form, name, label) => {
  const value = text(form, name);
  if (!value) throw new Error(`${label} is required.`);
  return value;
};

const number = (form, name, fallback = 0) => {
  const value = text(form, name);
  return value ? Number(value) : fallback;
};

const request = async (url, { method = "POST", body } = {}) => {
  const response = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof payload.detail === "string" ? payload.detail : "The change could not be saved.";
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  return payload;
};

const currentReadPayload = (form) => {
  const pageId = text(form, "page_id");
  const findingId = text(form, "finding_id");
  const note = text(form, "reference_note");
  if (pageId && findingId) {
    throw new Error("Use either one Page ID or one Finding ID for this Current Read reference.");
  }
  if ((pageId || findingId) && !note) {
    throw new Error("Explain why the exact Page or Finding matters.");
  }
  if (!pageId && !findingId && note) {
    throw new Error("Add the exact Page or Finding ID for this reference note, or clear the note.");
  }
  const reference = pageId
    ? { page_id: pageId, note, display_order: 0 }
    : findingId
      ? { finding_id: findingId, note, display_order: 0 }
      : null;
  return {
    expected_revision_number: number(form, "expected_revision_number"),
    assessment: required(form, "assessment", "Current assessment"),
    uncertainty_summary: text(form, "uncertainty_summary"),
    next_move: text(form, "next_move"),
    change_reason: required(form, "change_reason", "Why this changed"),
    authoring_actor: required(form, "authoring_actor", "Recorded by"),
    references: reference ? [reference] : [],
  };
};

const payloadFor = (form) => {
  switch (form.dataset.investigationForm) {
    case "case-create":
      return { title: required(form, "title", "Case title") };
    case "thread-create":
      return {
        title: text(form, "title") || null,
        inquiry: required(form, "inquiry", "Inquiry"),
        actor: required(form, "actor", "Recorded by"),
        section_id: text(form, "section_id") || null,
        parent_thread_id: text(form, "parent_thread_id") || null,
        display_order: number(form, "display_order"),
      };
    case "section-create":
      return {
        title: required(form, "title", "Section title"),
        display_order: number(form, "display_order"),
      };
    case "current-read":
      return currentReadPayload(form);
    case "state-change": {
      const nextState = required(form, "new_state", "New state");
      const payload = {
        expected_state: required(form, "expected_state", "Expected state"),
        new_state: nextState,
        reason: required(form, "reason", "Reason"),
        actor: required(form, "actor", "Recorded by"),
      };
      if (nextState === "waiting") {
        payload.requested_input = required(form, "requested_input", "What is needed");
        payload.decline_consequence = required(form, "decline_consequence", "If declined");
        payload.recommendation = text(form, "recommendation") || null;
      }
      return payload;
    }
    case "resolution": {
      const payload = {
        expected_state: required(form, "expected_state", "Expected state"),
        basis_current_read_id: required(form, "basis_current_read_id", "Current Read"),
        statement: required(form, "statement", "Resolution"),
        remaining_uncertainty: text(form, "remaining_uncertainty"),
        stop_reason: required(form, "stop_reason", "Why work stopped"),
        accepted_by: required(form, "accepted_by", "Accepted by"),
      };
      const supersedes = text(form, "supersedes_resolution_id");
      if (supersedes) {
        payload.supersedes_resolution_id = supersedes;
        payload.supersession_reason = required(form, "supersession_reason", "Why this replaces the earlier Resolution");
      }
      return payload;
    }
    case "reopen":
      return {
        expected_state: required(form, "expected_state", "Expected state"),
        reason: required(form, "reason", "Why reopen"),
        actor: required(form, "actor", "Recorded by"),
      };
    case "thread-organize":
      return {
        section_id: text(form, "section_id") || null,
        parent_thread_id: text(form, "parent_thread_id") || null,
        display_order: number(form, "display_order"),
      };
    case "relation-create":
      return {
        target_thread_id: required(form, "target_thread_id", "Connected Thread"),
        relation_type: required(form, "relation_type", "Relationship"),
        rationale: required(form, "rationale", "Why this connection is useful"),
        actor: required(form, "actor", "Recorded by"),
      };
    case "finding-contribution":
      return {
        finding_id: required(form, "finding_id", "Finding ID"),
        thread_id: required(form, "thread_id", "Thread"),
        resolution_id: text(form, "resolution_id") || null,
        contribution_note: required(form, "contribution_note", "Contribution note"),
        display_order: number(form, "display_order"),
        created_by: required(form, "created_by", "Recorded by"),
      };
    default:
      throw new Error("This investigation form is not configured.");
  }
};

const endpointFor = (form, payload) => {
  const template = form.dataset.endpoint;
  return template.replace(/\{([a-z_]+)\}/g, (_match, field) => encodeURIComponent(payload[field] || ""));
};

const finish = (form, payload) => {
  switch (form.dataset.success) {
    case "case":
      window.location.assign(`/cases/${payload.case.id}`);
      break;
    case "thread":
      window.location.assign(`/threads/${payload.thread.id}`);
      break;
    default:
      window.location.reload();
  }
};

document.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-investigation-form]");
  if (!form) return;
  event.preventDefault();
  if (!form.reportValidity()) return;

  const status = form.querySelector("[data-form-status]");
  const controls = [...form.querySelectorAll("button, input, textarea, select")];
  try {
    const payload = payloadFor(form);
    const endpoint = endpointFor(form, payload);
    const method = form.dataset.method || "POST";
    controls.forEach((control) => { control.disabled = true; });
    form.setAttribute("aria-busy", "true");
    if (status) status.textContent = "Saving…";
    const response = await request(endpoint, { method, body: payload });
    if (status) status.textContent = "Saved. Opening the updated investigation…";
    finish(form, response);
  } catch (error) {
    form.closest("details")?.setAttribute("open", "");
    if (status) status.textContent = error.message;
  } finally {
    controls.forEach((control) => { control.disabled = false; });
    form.removeAttribute("aria-busy");
  }
});
