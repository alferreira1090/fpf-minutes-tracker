(() => {
  const form = document.querySelector("form[data-batches-url]");
  const input = form.elements.namedItem("files");
  const league = form.elements.namedItem("league_label");
  const submit = form.querySelector("button[type=submit]");
  const progress = document.getElementById("upload-progress");
  const results = document.getElementById("upload-results");
  const tbody = results.querySelector("tbody");
  const { batchesUrl, maxFiles, maxBytes, chunkBytes } = form.dataset;
  const chunkSize = Number(chunkBytes);
  const binary = "application/octet-stream";
  const transferError = "Não foi possível concluir a transferência. Pode selecionar o ficheiro novamente.";

  class UploadRejection extends Error {}

  async function send(url, method, body, type, wantsOutcome = false) {
    // Retry an ambiguous transport failure once. All staging operations are idempotent.
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        const response = await fetch(url, {
          method, body, headers: type ? { "Content-Type": type } : {},
          redirect: "error", signal: AbortSignal.timeout(60000),
        });
        if (response.ok) {
          if (!wantsOutcome && response.status === 204) return;
          if (wantsOutcome && response.headers.get("X-Upload-Outcome") === "1") return await response.text();
          throw new UploadRejection(transferError);
        }
        if (response.status < 500) {
          const detail = response.headers.get("Content-Type")?.startsWith("application/json")
            ? (await response.json()).detail : null;
          throw new UploadRejection(typeof detail === "string" ? detail : transferError);
        }
      } catch (error) {
        if (error instanceof UploadRejection) throw error;
      }
    }
    throw new UploadRejection(transferError);
  }

  function pendingRow(file) {
    const row = tbody.insertRow();
    const name = row.insertCell();
    name.className = "l";
    name.textContent = file.name;
    row.insertCell().textContent = "—";
    const status = row.insertCell();
    status.className = "c muted";
    status.textContent = "Em espera";
    const detail = row.insertCell();
    detail.className = "l";
    detail.style.whiteSpace = "normal";
    return row;
  }

  function replaceRow(row, fragment) {
    // A same-origin response carrying the outcome header is the autoescaped Jinja row, not uploaded HTML.
    row.insertAdjacentHTML("beforebegin", fragment);
    const confirm = row.previousElementSibling.querySelector("button");
    if (confirm) confirm.disabled = true;
    row.remove();
  }

  function rejectRow(row, message) {
    row.cells[2].className = "c status-bad";
    row.cells[2].textContent = "Rejeitado";
    row.cells[3].textContent = message;
  }

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (submit.disabled) return;
    const files = Array.from(input.files);
    if (files.length === 0 || files.length > Number(maxFiles)) {
      progress.textContent = `Selecione entre 1 e ${maxFiles} ficheiros de cada vez.`;
      return;
    }
    submit.disabled = input.disabled = league.disabled = true;
    tbody.replaceChildren();
    const rows = files.map(pendingRow);
    results.hidden = false;
    progress.textContent = "A preparar o carregamento…";
    try {
      const batch = `${batchesUrl}/${crypto.randomUUID()}`;
      const manifest = { files: files.map(({ name, size }) => ({ name, size })), league_label: league.value };
      await send(batch, "PUT", JSON.stringify(manifest), "application/json");
      for (const [i, file] of files.entries()) {
        const row = rows[i];
        const url = `${batch}/files/${i}`;
        progress.textContent = `A processar o ficheiro ${i + 1} de ${files.length}…`;
        try {
          if (file.size > 0 && file.size <= Number(maxBytes)) {
            for (let offset = 0; offset < file.size; offset += chunkSize) {
              row.cells[2].textContent = `A carregar (${Math.floor(100 * offset / file.size)}%)`;
              await send(`${url}/chunks/${offset / chunkSize}`, "PUT", file.slice(offset, offset + chunkSize), binary);
            }
          }
          row.cells[2].textContent = "A verificar…";
          replaceRow(row, await send(`${url}/finalize`, "POST", undefined, undefined, true));
        } catch (error) {
          // Release staged bytes if possible without undoing an import whose response was lost.
          try {
            replaceRow(row, await send(url, "DELETE", undefined, undefined, true));
          } catch {
            rejectRow(row, error instanceof UploadRejection ? error.message : transferError);
          }
        }
      }
      progress.textContent = "Carregamento concluído. Consulte o resultado de cada ficheiro.";
    } catch (error) {
      const message = error instanceof UploadRejection ? error.message : "Não foi possível iniciar o carregamento.";
      for (const row of rows) rejectRow(row, message);
      progress.textContent = message;
    } finally {
      submit.disabled = input.disabled = league.disabled = false;
      tbody.querySelectorAll("button:disabled").forEach(button => { button.disabled = false; });
    }
  });
  submit.disabled = false;
})();
