"use strict";

// Sends the chosen photos one after the other and shows how each is getting on.
(function () {
  const input = document.getElementById("photos");
  const list = document.getElementById("list");

  function row(file) {
    const item = document.createElement("li");
    const name = document.createElement("span");
    const state = document.createElement("progress");
    name.textContent = file.name;
    state.max = 1;
    item.append(name, " ", state);
    if (file.size > window.SHOP.warnAbove) {
      const note = document.createElement("em");
      note.textContent = window.SHOP.large;
      item.append(" ", note);
    }
    list.append(item);
    return { item, state };
  }

  function send(file, shown) {
    return new Promise((resolve) => {
      const form = new FormData();
      form.append("album", document.title);
      form.append("photo", file, file.name);
      const request = new XMLHttpRequest();
      request.open("POST", "/api/photos");
      request.upload.onprogress = (event) => { shown.state.value = event.loaded / event.total; };
      request.onloadend = () => {
        shown.state.remove();
        shown.item.dataset.state = request.status === 201 ? "done" : "failed";
        if (request.status !== 201) shown.item.append(" \u2717");
        resolve();
      };
      request.send(form);
    });
  }

  input.addEventListener("change", async () => {
    const chosen = Array.from(input.files, (file) => [file, row(file)]);
    input.value = "";
    for (const [file, shown] of chosen) await send(file, shown);
  });
})();
