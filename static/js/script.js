document.addEventListener("DOMContentLoaded", function () {
    const fileInput = document.getElementById("resume");
    const dropZone = document.getElementById("drop-zone");
    const fileName = document.getElementById("file-name");

    function showFileName(files) {
        if (!fileName) {
            return;
        }
        fileName.textContent = files && files.length ? files[0].name : "No file selected";
    }

    if (fileInput) {
        fileInput.addEventListener("change", function () {
            showFileName(fileInput.files);
        });
    }

    if (dropZone && fileInput) {
        ["dragenter", "dragover"].forEach(function (eventName) {
            dropZone.addEventListener(eventName, function (event) {
                event.preventDefault();
                dropZone.classList.add("drag-over");
            });
        });

        ["dragleave", "drop"].forEach(function (eventName) {
            dropZone.addEventListener(eventName, function (event) {
                event.preventDefault();
                dropZone.classList.remove("drag-over");
            });
        });

        dropZone.addEventListener("drop", function (event) {
            const files = event.dataTransfer && event.dataTransfer.files;
            if (!files || !files.length) {
                return;
            }
            try {
                const transfer = new DataTransfer();
                Array.from(files).forEach(function (file) {
                    transfer.items.add(file);
                });
                fileInput.files = transfer.files;
            } catch (error) {
                showFileName(files);
                return;
            }
            showFileName(fileInput.files);
        });
    }

    function nextIndex(list, prefix) {
        let highest = -1;
        const pattern = new RegExp("^" + prefix + "-(\\d+)-");
        list.querySelectorAll("[name]").forEach(function (element) {
            const match = pattern.exec(element.getAttribute("name"));
            if (match) {
                highest = Math.max(highest, parseInt(match[1], 10));
            }
        });
        return highest + 1;
    }

    function reindexList(list, prefix) {
        const pattern = new RegExp("^" + prefix + "-(\\d+)-(.+)$");
        Array.from(list.children).forEach(function (item, index) {
            if (!item.classList.contains("repeat-item")) {
                return;
            }
            item.querySelectorAll("[name]").forEach(function (element) {
                const match = pattern.exec(element.getAttribute("name"));
                if (match) {
                    element.setAttribute("name", prefix + "-" + index + "-" + match[2]);
                }
            });
        });
    }

    document.querySelectorAll("[data-add]").forEach(function (button) {
        button.addEventListener("click", function () {
            const template = document.getElementById(button.dataset.template);
            const list = document.getElementById(button.dataset.list);
            const prefix = button.dataset.prefix;
            if (!template || !list) {
                return;
            }
            const index = nextIndex(list, prefix);
            const fragment = template.content.cloneNode(true);
            fragment.querySelectorAll("[name]").forEach(function (element) {
                element.setAttribute(
                    "name",
                    element.getAttribute("name").replace(/__INDEX__/g, index)
                );
            });
            list.appendChild(fragment);
            reindexList(list, prefix);
            const added = list.lastElementChild;
            if (added) {
                const input = added.querySelector("input, select, textarea");
                if (input) {
                    input.focus();
                }
            }
        });
    });

    document.addEventListener("click", function (event) {
        const removeButton = event.target instanceof Element ? event.target.closest(".remove-item") : null;
        if (!removeButton) {
            return;
        }
        const item = removeButton.closest(".repeat-item");
        const list = item && item.parentElement;
        if (!list) {
            return;
        }
        item.remove();
        const prefix = item.dataset.prefix;
        if (prefix) {
            reindexList(list, prefix);
        }
    });

    const processingPage = document.getElementById("processing-page");
    if (processingPage) {
        const jobId = processingPage.dataset.jobId;
        const apiUrl = processingPage.dataset.apiUrl || "/api/job/" + encodeURIComponent(jobId);
        const previewUrl = processingPage.dataset.previewUrl || "/preview?job_id=" + encodeURIComponent(jobId);
        const progressBar = document.getElementById("progress-bar");
        const progress = processingPage.querySelector(".progress");
        const message = document.getElementById("processing-message");
        const errorBox = document.getElementById("processing-error");
        let finished = false;

        function applyStatus(data) {
            const value = Math.max(0, Math.min(100, Number(data.progress) || 0));
            if (progressBar) {
                progressBar.style.width = value + "%";
            }
            if (progress) {
                progress.setAttribute("aria-valuenow", String(value));
            }
            if (message && data.message) {
                message.textContent = data.message;
            }
            if (errorBox) {
                if (data.status === "error") {
                    errorBox.textContent = data.error || data.message || "Resume processing failed.";
                    errorBox.classList.remove("hidden");
                } else {
                    errorBox.classList.add("hidden");
                }
            }
            if (data.status === "complete" && !finished) {
                finished = true;
                window.location.href = previewUrl;
            }
        }

        function poll() {
            if (finished || !jobId) {
                return;
            }
            fetch(apiUrl, { cache: "no-store" })
                .then(function (response) {
                    if (response.status === 404) {
                        throw new Error("Job not found.");
                    }
                    if (!response.ok) {
                        throw new Error("Job status unavailable.");
                    }
                    return response.json();
                })
                .then(function (data) {
                    applyStatus(data);
                    if (!finished && data.status !== "error") {
                        window.setTimeout(poll, 700);
                    }
                })
                .catch(function (error) {
                    if (errorBox) {
                        errorBox.textContent = error.message === "Job not found."
                            ? "This processing session was not found. Please upload the resume again."
                            : "Unable to check processing status. Retrying...";
                        errorBox.classList.remove("hidden");
                    }
                    if (error.message !== "Job not found.") {
                        window.setTimeout(poll, 1500);
                    }
                });
        }

        poll();
    }
});
