"use strict";

// ==========================================
// VISIONLAB - FRONTEND APPLICATION
// ==========================================

// ---------- DOM ELEMENTS ----------

const elements = {
    navItems: document.querySelectorAll(".nav-item"),
    pages: document.querySelectorAll(".page-section"),
    pageTitle: document.getElementById("page-title"),

    uploadInput: document.getElementById("image-upload"),
    selectedFile: document.getElementById("selected-file"),

    detectButton: document.getElementById("detect-button"),
    objectPrompt: document.getElementById("object-prompt"),
    objectPrompt: document.getElementById("object-prompt"),
    saveButton: document.getElementById("save-annotations"),
    clearButton: document.getElementById("clear-annotations"),
    manualLabel: document.getElementById("manual-label"),
    manualCategory: document.getElementById("manual-category"),
    annotationFilter: document.getElementById("annotation-filter"),

    imageGrid: document.getElementById("image-grid"),
    imageSearch: document.getElementById("library-search"),
    categoryFilter: document.getElementById("category-filter"),

    canvasStage: document.getElementById("canvas-stage"),
    canvasContainer: document.getElementById("image-workspace"),
    emptyCanvas: document.getElementById("empty-canvas"),
    previewImage: document.getElementById("preview-image"),

    canvas: document.getElementById("annotation-canvas"),
    annotationList: document.getElementById("annotation-list"),

    zoomIn: document.getElementById("zoom-in"),
    zoomOut: document.getElementById("zoom-out"),
    zoomLevel: document.getElementById("zoom-level"),
    resetZoom: document.getElementById("reset-zoom"),

    selectedImageName: document.getElementById("selected-image-name"),
    canvasDimensions: document.getElementById("canvas-dimensions"),
    imageStatus: document.getElementById("image-status"),

    totalImages: document.getElementById("total-images"),
    totalAnnotations: document.getElementById("total-annotations"),

    exportButton: document.getElementById("export-button"),
    studioExportButton: document.getElementById("studio-export-button"),
    exportMessage: document.getElementById("export-message"),

    toast: document.getElementById("toast"),

    toolButtons: document.querySelectorAll(".tool-option"),

    previousPage: document.getElementById("previous-page"),
    nextPage: document.getElementById("next-page"),
    currentPage: document.getElementById("current-page"),
    totalPages: document.getElementById("total-pages")
};


// ---------- APPLICATION STATE ----------

let images = [];

let selectedImage = null;

let annotations = [];

let temporaryBoxes = [];

let selectedBoxIndex = null;

let annotationView = "all";

let currentTool = "select";

let zoom = 1;

let toastTimer = null;

let currentPage = 1;

let pageSize = 50;

let totalImageCount = 0;

let isDrawing = false;

let startPoint = null;

let currentPoint = null;


// ---------- API CONFIGURATION ----------

// Detect the JupyterHub/Datalab proxy prefix automatically.
// Example: /user/<username>/proxy/8000/
const proxyMatch = window.location.pathname.match(
    /^(.*?\/proxy\/\d+)(?:\/|$)/
);

const API_BASE = proxyMatch ? `${proxyMatch[1]}/` : "/";

function appURL(path) {
    const cleanPath = String(path).replace(/^\/+/, "");
    return `${API_BASE}${cleanPath}`;
}


async function apiRequest(url, options = {}) {

    const response = await fetch(appURL(url), options);

    if (!response.ok) {

        let message = "Something went wrong.";

        try {

            const errorData = await response.json();

            message =
                errorData.detail ||
                errorData.message ||
                message;

        } catch (error) {

            console.error("Could not read API error:", error);
        }

        throw new Error(message);
    }

    const contentType = response.headers.get("content-type");

    if (contentType && contentType.includes("application/json")) {

        return await response.json();
    }

    return response;
}


// ---------- HELPER FUNCTIONS ----------

function showToast(message, type = "success") {

    elements.toast.textContent = message;

    elements.toast.className = `toast ${type} show`;

    clearTimeout(toastTimer);

    toastTimer = setTimeout(() => {

        elements.toast.classList.remove("show");

    }, 3000);
}


function formatFileSize(bytes) {

    if (!bytes) return "0 KB";

    const kb = bytes / 1024;

    if (kb < 1024) {

        return `${kb.toFixed(1)} KB`;
    }

    return `${(kb / 1024).toFixed(2)} MB`;
}


function escapeHTML(value) {

    return String(value ?? "").replace(/[&<>"']/g, character => {

        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        };

        return entities[character];
    });
}


// ---------- NAVIGATION ----------

function navigateTo(pageName) {

    elements.pages.forEach(page => {

        page.classList.remove("active");

        // The HTML section IDs are: overview, studio, library, analytics, exports.
        if (page.id === pageName) {

            page.classList.add("active");
        }
    });

    elements.navItems.forEach(item => {

        item.classList.remove("active");

        if (item.dataset.page === pageName) {

            item.classList.add("active");
        }
    });

    const titles = {
        overview: "Overview",
        library: "Image Library",
        studio: "Annotation Studio",
        analytics: "AI Analytics",
        exports: "Export Center",
        "saved-annotations": "Saved Annotations"
    };

    elements.pageTitle.textContent =
        titles[pageName] || "VisionLab";
}


elements.navItems.forEach(item => {

    item.addEventListener("click", () => {

        const pageName = item.dataset.page;

        navigateTo(pageName);
    });
});

// Support buttons and links that use data-navigate="page".
document.querySelectorAll("[data-navigate]").forEach(item => {

    item.addEventListener("click", event => {

        event.preventDefault();
        navigateTo(item.dataset.navigate);
    });
});


// ---------- IMAGE UPLOAD ----------

elements.uploadInput.addEventListener("change", async event => {

    const files = Array.from(event.target.files);

    if (!files.length) return;

    elements.selectedFile.textContent =
        `${files.length} file(s) selected`;

    const formData = new FormData();

    files.forEach(file => {

        formData.append("files", file);
    });

    try {

        showToast("Uploading images...");

        const result = await apiRequest(
            "/api/images/upload",
            {
                method: "POST",
                body: formData
            }
        );

        showToast(
            result.message || "Images uploaded successfully."
        );

        await loadImages();

        await updateDashboard();

    } catch (error) {

        console.error("Upload error:", error);

        showToast(error.message, "error");

    } finally {

        elements.uploadInput.value = "";
    }
});


// ---------- LOAD IMAGES ----------

async function loadImages() {

    try {

        const result = await apiRequest(
            `/api/images?page=${currentPage}&limit=${pageSize}`
        );

        images = Array.isArray(result)
            ? result
            : (result.images || []);

        totalImageCount =
            result.total ||
            result.total_images ||
            images.length;

        renderImageGrid();

        updatePagination();

    } catch (error) {

        console.error("Image loading error:", error);

        showToast("Could not load images.", "error");
    }
}


// ---------- RENDER IMAGE GRID ----------

function renderImageGrid() {

    if (!elements.imageGrid) return;

    elements.imageGrid.innerHTML = "";

    if (!images.length) {

        elements.imageGrid.innerHTML = `
            <div class="empty-state">
                <h3>No images found</h3>
                <p>Upload images to get started.</p>
            </div>
        `;

        return;
    }

    images.forEach(image => {

        const card = document.createElement("div");

        card.className = "image-card";

        if (
            selectedImage &&
            selectedImage.id === image.id
        ) {

            card.classList.add("selected");
        }

        const imageURL = appURL(
            `/api/images/${image.id}/file`
        );

        card.innerHTML = `
            <div class="image-card-preview">

                <img
                    src="${imageURL}"
                    alt="${escapeHTML(image.filename)}"
                    loading="lazy"
                >

            </div>

            <div class="image-card-info">

                <h4>
                    ${escapeHTML(image.filename)}
                </h4>

                <p>
                    ${escapeHTML(image.category || "Unclassified")}
                </p>

            </div>
        `;

        card.addEventListener("click", () => {

            selectImage(image);

            navigateTo("studio");
        });

        elements.imageGrid.appendChild(card);
    });
}


// ---------- IMAGE SEARCH ----------

if (elements.imageSearch) {

    elements.imageSearch.addEventListener("input", () => {

        const searchValue =
            elements.imageSearch.value.toLowerCase().trim();

        const filteredImages = images.filter(image => {

            return image.filename
                .toLowerCase()
                .includes(searchValue);
        });

        renderFilteredImages(filteredImages);
    });
}


function renderFilteredImages(filteredImages) {

    elements.imageGrid.innerHTML = "";

    if (!filteredImages.length) {

        elements.imageGrid.innerHTML = `
            <div class="empty-state">
                <h3>No matching images</h3>
            </div>
        `;

        return;
    }

    filteredImages.forEach(image => {

        const card = document.createElement("div");

        card.className = "image-card";

        card.innerHTML = `
            <div class="image-card-preview">

                <img
                    src="${appURL(`/api/images/${image.id}/file`)}"
                    alt="${escapeHTML(image.filename)}"
                    loading="lazy"
                >

            </div>

            <div class="image-card-info">

                <h4>
                    ${escapeHTML(image.filename)}
                </h4>

                <p>
                    ${escapeHTML(image.category || "Unclassified")}
                </p>

            </div>
        `;

        card.addEventListener("click", () => {

            selectImage(image);

            navigateTo("studio");
        });

        elements.imageGrid.appendChild(card);
    });
}


// ---------- CATEGORY FILTER ----------

if (elements.categoryFilter) {

    elements.categoryFilter.addEventListener("change", () => {

        const selectedCategory =
            elements.categoryFilter.value;

        if (!selectedCategory || selectedCategory === "All") {

            renderImageGrid();

            return;
        }

        const filteredImages = images.filter(image => {

            return image.category === selectedCategory;
        });

        renderFilteredImages(filteredImages);
    });
}


// ---------- PAGINATION ----------

function updatePagination() {

    if (!elements.currentPage || !elements.totalPages) {
        return;
    }

    const totalPages = Math.max(
        1,
        Math.ceil(totalImageCount / pageSize)
    );

    elements.currentPage.textContent = currentPage;

    elements.totalPages.textContent = totalPages;

    if (elements.previousPage) {

        elements.previousPage.disabled =
            currentPage <= 1;
    }

    if (elements.nextPage) {

        elements.nextPage.disabled =
            currentPage >= totalPages;
    }
}


if (elements.previousPage) {

    elements.previousPage.addEventListener("click", async () => {

        if (currentPage > 1) {

            currentPage--;

            await loadImages();
        }
    });
}


if (elements.nextPage) {

    elements.nextPage.addEventListener("click", async () => {

        const totalPages = Math.ceil(
            totalImageCount / pageSize
        );

        if (currentPage < totalPages) {

            currentPage++;

            await loadImages();
        }
    });
}


// ---------- SELECT IMAGE ----------

function selectImage(image, targetAnnotationId = null) {

    selectedImage = image;

    temporaryBoxes = [];

    annotations = [];

    selectedBoxIndex = null;

    elements.emptyCanvas.hidden = true;

    elements.canvasStage.hidden = false;

    elements.previewImage.onload = async () => {

        const width = elements.previewImage.naturalWidth;

        const height = elements.previewImage.naturalHeight;

        elements.canvas.width = width;

        elements.canvas.height = height;

        elements.canvasStage.style.width = `${width}px`;

        elements.canvasStage.style.height = `${height}px`;

        elements.selectedFile.textContent = image.filename;

        elements.canvasDimensions.textContent =
            `${width} × ${height}`;

        elements.imageStatus.textContent = "Image loaded";

        zoom = 1;

        fitImageToWorkspace();

        updateZoom();

        await loadAnnotations();

        // Select the requested saved annotation, if supplied.
        if (targetAnnotationId !== null) {

            const targetIndex = annotations.findIndex(
                annotation =>
                    Number(annotation.id) === Number(targetAnnotationId)
            );

            if (targetIndex !== -1) {

                selectedBoxIndex = targetIndex;

                updateAnnotationList();

                drawCanvas();

            } else {

                showToast(
                    "The requested annotation could not be found.",
                    "error"
                );
            }
        }

        drawCanvas();
    };

    elements.previewImage.onerror = () => {

        showToast("Could not load the selected image.", "error");
    };

    elements.previewImage.src =
        appURL(`/api/images/${image.id}/file?time=${Date.now()}`);
}


// ---------- LOAD SAVED ANNOTATIONS ----------

async function loadAnnotations() {

    if (!selectedImage) return;

    try {

        const result = await apiRequest(
            `/api/images/${selectedImage.id}/annotations`
        );

        const annotationRows = Array.isArray(result)
            ? result
            : (result.annotations || []);

        annotations = annotationRows.map(annotation => ({

            id: annotation.id,

            label: annotation.label,

            x1: annotation.x_min,

            y1: annotation.y_min,

            x2: annotation.x_max,

            y2: annotation.y_max,

            confidence: annotation.confidence,

            source: annotation.source || "manual",

            saved: true
        }));

        updateAnnotationList();

        drawCanvas();

    } catch (error) {

        console.error("Annotation loading error:", error);

        showToast("Could not load saved annotations.", "error");
    }
}


// ---------- COORDINATE CONVERSION ----------

function getMousePosition(event) {

    const rect = elements.canvas.getBoundingClientRect();

    return {

        x: (event.clientX - rect.left) *
            (elements.canvas.width / rect.width),

        y: (event.clientY - rect.top) *
            (elements.canvas.height / rect.height)
    };
}


// ---------- DRAW CANVAS ----------

function drawCanvas() {

    const context = elements.canvas.getContext("2d");

    context.clearRect(
        0,
        0,
        elements.canvas.width,
        elements.canvas.height
    );

    annotations.forEach((box, index) => {

        if (annotationMatchesView(box)) {
            drawBox(context, box, index);
        }
    });

    temporaryBoxes.forEach((box, index) => {

        drawBox(context, box, annotations.length + index);
    });

    if (isDrawing && startPoint && currentPoint) {

        const width = currentPoint.x - startPoint.x;

        const height = currentPoint.y - startPoint.y;

        context.strokeStyle = "#00d4ff";

        context.lineWidth = 3;

        context.setLineDash([7, 5]);

        context.strokeRect(
            startPoint.x,
            startPoint.y,
            width,
            height
        );

        context.setLineDash([]);
    }
}


// ---------- DRAW ANNOTATION BOX ----------

function drawBox(context, box, index) {

    const x = Math.min(box.x1, box.x2);

    const y = Math.min(box.y1, box.y2);

    const width = Math.abs(box.x2 - box.x1);

    const height = Math.abs(box.y2 - box.y1);

    const isSelected = selectedBoxIndex === index;

    context.strokeStyle = isSelected
        ? "#ffcc00"
        : "#00d4ff";

    context.lineWidth = isSelected ? 4 : 2;

    context.fillStyle = isSelected
        ? "rgba(255, 204, 0, 0.12)"
        : "rgba(0, 212, 255, 0.08)";

    context.fillRect(x, y, width, height);

    context.strokeRect(x, y, width, height);

    if (box.label) {

        context.font = "16px Arial";

        const textWidth =
            context.measureText(box.label).width;

        context.fillStyle = isSelected
            ? "#ffcc00"
            : "#00d4ff";

        context.fillRect(
            x,
            Math.max(0, y - 24),
            textWidth + 12,
            24
        );

        context.fillStyle = "#111";

        context.fillText(
            box.label,
            x + 6,
            Math.max(17, y - 7)
        );
    }
}


// ---------- TOOL SELECTION ----------

function setTool(tool) {

    currentTool = tool;

    elements.toolButtons.forEach(button => {

        button.classList.remove("active");

        if (button.dataset.tool === tool) {

            button.classList.add("active");
        }
    });

    if (elements.canvas) {

        elements.canvas.style.cursor =
            tool === "select" ? "default" : "crosshair";
    }
}


elements.toolButtons.forEach(button => {

    button.addEventListener("click", () => {

        setTool(button.dataset.tool);
    });
});


// ---------- CANVAS MOUSE EVENTS ----------

elements.canvas.addEventListener("mousedown", event => {

    if (!selectedImage) return;

    if (currentTool === "select") {

        const point = getMousePosition(event);

        selectBoxAtPoint(point);

        return;
    }

    if (currentTool === "box") {

        isDrawing = true;

        startPoint = getMousePosition(event);

        currentPoint = startPoint;

        drawCanvas();
    }
});


elements.canvas.addEventListener("mousemove", event => {

    if (!isDrawing) return;

    currentPoint = getMousePosition(event);

    drawCanvas();
});


elements.canvas.addEventListener("mouseup", event => {

    if (!isDrawing) return;

    isDrawing = false;

    currentPoint = getMousePosition(event);

    const newBox = {

        id: null,

        label: (
            elements.manualLabel?.value.trim() ||
            elements.manualCategory?.value ||
            "Unlabelled"
        ),

        x1: Math.min(startPoint.x, currentPoint.x),

        y1: Math.min(startPoint.y, currentPoint.y),

        x2: Math.max(startPoint.x, currentPoint.x),

        y2: Math.max(startPoint.y, currentPoint.y),

        confidence: null,

        source: "manual",

        saved: false
    };

    const width = newBox.x2 - newBox.x1;

    const height = newBox.y2 - newBox.y1;

    if (width > 3 && height > 3) {

        annotations.push(newBox);

        selectedBoxIndex = annotations.length - 1;

        updateAnnotationList();

        showToast("Annotation box created.");
    }

    startPoint = null;

    currentPoint = null;

    drawCanvas();
});


elements.canvas.addEventListener("mouseleave", () => {

    if (isDrawing) {

        isDrawing = false;

        startPoint = null;

        currentPoint = null;

        drawCanvas();
    }
});


// ---------- SELECT BOX ----------

function selectBoxAtPoint(point) {

    selectedBoxIndex = null;

    for (let index = annotations.length - 1; index >= 0; index--) {

        const box = annotations[index];

        const x1 = Math.min(box.x1, box.x2);

        const x2 = Math.max(box.x1, box.x2);

        const y1 = Math.min(box.y1, box.y2);

        const y2 = Math.max(box.y1, box.y2);

        if (
            point.x >= x1 &&
            point.x <= x2 &&
            point.y >= y1 &&
            point.y <= y2
        ) {

            selectedBoxIndex = index;

            break;
        }
    }

    updateAnnotationList();

    drawCanvas();
}


// ---------- ANNOTATION FILTERS AND LIST ----------

function annotationMatchesView(annotation) {
    if (annotationView === "manual") {
        return (annotation.source || "manual").toLowerCase() === "manual";
    }
    if (annotationView === "ai") {
        return (annotation.source || "").toLowerCase() === "ai";
    }
    return true;
}

if (elements.annotationFilter) {
    elements.annotationFilter.addEventListener("change", () => {
        annotationView = elements.annotationFilter.value || "all";
        selectedBoxIndex = null;
        updateAnnotationList();
        drawCanvas();
    });
}

function updateAnnotationList() {

    if (!elements.annotationList) return;

    elements.annotationList.innerHTML = "";

    const visibleAnnotations = annotations
        .map((annotation, index) => ({ annotation, index }))
        .filter(item => annotationMatchesView(item.annotation));

    if (!visibleAnnotations.length) {
        elements.annotationList.innerHTML = `
            <div class="empty-state">
                <p>No ${annotationView === "all" ? "" : annotationView + " "}annotations available.</p>
            </div>
        `;
        return;
    }

    visibleAnnotations.forEach(({ annotation, index }) => {

        const item = document.createElement("div");
        item.className = "annotation-item";

        if (selectedBoxIndex === index) {
            item.classList.add("active");
        }

        const confidenceText = annotation.confidence == null
            ? ""
            : ` · ${(Number(annotation.confidence) * 100).toFixed(1)}%`;

        item.innerHTML = `
            <div class="annotation-item-info">
                <strong>${escapeHTML(annotation.label)}</strong>
                <small>${escapeHTML(annotation.source || "manual")}${confidenceText}</small>
            </div>
            <button class="delete-annotation" type="button" title="Delete annotation">
                Delete
            </button>
        `;

        item.addEventListener("click", event => {
            if (event.target.closest(".delete-annotation")) return;
            selectedBoxIndex = index;
            updateAnnotationList();
            drawCanvas();
        });

        item.querySelector(".delete-annotation")
            .addEventListener("click", () => deleteAnnotation(index));

        elements.annotationList.appendChild(item);
    });
}


// ---------- DELETE ANNOTATION ----------

function deleteAnnotation(index) {

    if (index < 0 || index >= annotations.length) return;

    annotations.splice(index, 1);

    selectedBoxIndex = null;

    updateAnnotationList();

    drawCanvas();

    showToast("Annotation removed.");
}


// ---------- SAVE ANNOTATIONS ----------

if (elements.saveButton) {

    elements.saveButton.addEventListener("click", saveAnnotations);
}


async function saveAnnotations() {

    if (!selectedImage) {
        showToast("Please select an image first.", "error");
        return;
    }

    const unsavedAnnotations = annotations.filter(box => !box.saved);

    if (!unsavedAnnotations.length) {
        showToast("There are no new annotations to save.", "error");
        return;
    }

    try {
        for (const box of unsavedAnnotations) {
            const payload = {
                label: box.label,
                box: [
                    Math.round(Math.min(box.x1, box.x2)),
                    Math.round(Math.min(box.y1, box.y2)),
                    Math.round(Math.max(box.x1, box.x2)),
                    Math.round(Math.max(box.y1, box.y2))
                ],
                confidence: box.confidence ?? null,
                source: box.source || "manual"
            };

            const saved = await apiRequest(
                `/api/images/${selectedImage.id}/annotations`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                }
            );

            box.saved = true;
            if (saved && saved.id != null) box.id = saved.id;
        }

        showToast("Annotations saved successfully.");
        await loadAnnotations();
        await updateDashboard();

    } catch (error) {
        console.error("Annotation save error:", error);
        showToast(error.message, "error");
    }
}


// ---------- CLEAR ANNOTATIONS ----------

if (elements.clearButton) {

    elements.clearButton.addEventListener("click", () => {

        if (!annotations.length) return;

        const confirmed = confirm(
            "Are you sure you want to clear all annotations?"
        );

        if (!confirmed) return;

        annotations = [];

        temporaryBoxes = [];

        selectedBoxIndex = null;

        updateAnnotationList();

        drawCanvas();

        showToast("Annotations cleared.");
    });
}


// ---------- AI DETECTION ----------

if (elements.detectButton) {

    elements.detectButton.addEventListener("click", runDetection);
}


async function runDetection() {

    if (!selectedImage) {

        showToast("Please select an image first.", "error");

        return;
    }

    const prompt = elements.objectPrompt?.value.trim();

    if (!prompt) {
        showToast("Please enter what you want to detect.", "error");
        elements.objectPrompt?.focus();
        return;
    }

    try {

        showToast("Running AI detection...");

        const result = await apiRequest(
            `/api/images/${selectedImage.id}/detect?prompt=${encodeURIComponent(prompt)}`,
            {
                method: "POST"
            }
        );

        const detections = result.detections || [];

        const scaleX =
            elements.canvas.width / elements.previewImage.naturalWidth;

        const scaleY =
            elements.canvas.height / elements.previewImage.naturalHeight;

        detections.forEach(detection => {

            annotations.push({

                id: null,

                label: detection.label || "object",

                x1: detection.box[0] * scaleX,

                y1: detection.box[1] * scaleY,

                x2: detection.box[2] * scaleX,

                y2: detection.box[3] * scaleY,

                confidence: detection.confidence,

                source: "ai",

                saved: false
            });
        });

        updateAnnotationList();

        drawCanvas();

        showToast(
            `${detections.length} detection(s) found.`
        );

    } catch (error) {

        console.error("Detection error:", error);

        showToast(error.message, "error");
    }
}


// ---------- IMAGE CATEGORY UPDATE ----------

async function updateImageCategory(imageId, category) {

    try {

        await apiRequest(
            `/api/images/${imageId}/category`,
            {
                method: "PATCH",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    category: category
                })
            }
        );

        showToast("Category updated.");

        await loadImages();

    } catch (error) {

        console.error("Category update error:", error);

        showToast(error.message, "error");
    }
}


// ---------- IMAGE FITTING ----------

function fitImageToWorkspace() {

    if (
        !selectedImage ||
        !elements.previewImage.naturalWidth
    ) {

        return;
    }

    const naturalWidth =
        elements.previewImage.naturalWidth;

    const naturalHeight =
        elements.previewImage.naturalHeight;

    const workspace = elements.canvasContainer;

    const availableWidth = Math.max(
        workspace.clientWidth - 48,
        200
    );

    const availableHeight = Math.max(
        workspace.clientHeight - 48,
        200
    );

    // Fit the image inside the available workspace.
    // Do not enlarge beyond the image's natural dimensions.

    const fitScale = Math.min(
        availableWidth / naturalWidth,
        availableHeight / naturalHeight,
        1
    );

    const displayWidth = Math.round(
        naturalWidth * fitScale
    );

    const displayHeight = Math.round(
        naturalHeight * fitScale
    );

    elements.canvasStage.style.width =
        `${displayWidth}px`;

    elements.canvasStage.style.height =
        `${displayHeight}px`;

    elements.previewImage.style.width =
        `${displayWidth}px`;

    elements.previewImage.style.height =
        `${displayHeight}px`;

    elements.canvas.style.width =
        `${displayWidth}px`;

    elements.canvas.style.height =
        `${displayHeight}px`;

    zoom = 1;
}


// ---------- ZOOM CONTROLS ----------

function updateZoom() {

    elements.canvasStage.style.transform =
        `scale(${zoom})`;

    elements.zoomLevel.textContent =
        `${Math.round(zoom * 100)}%`;
}


elements.zoomIn.addEventListener("click", () => {

    zoom = Math.min(zoom + 0.1, 3);

    updateZoom();
});


elements.zoomOut.addEventListener("click", () => {

    zoom = Math.max(zoom - 0.1, 0.2);

    updateZoom();
});


elements.resetZoom.addEventListener("click", () => {

    zoom = 1;

    updateZoom();
});


// Refit the selected image when the browser or workspace is resized.

let resizeTimer = null;

window.addEventListener("resize", () => {

    clearTimeout(resizeTimer);

    resizeTimer = setTimeout(() => {

        if (selectedImage) {

            fitImageToWorkspace();

            updateZoom();
        }

    }, 150);
});


// ---------- COCO EXPORT ----------

async function exportCOCO() {

    try {

        const response = await fetch(
            appURL("/api/export/coco")
        );

        if (!response.ok) {

            throw new Error("COCO export failed.");
        }

        const blob = await response.blob();

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");

        link.href = url;

        link.download = "visionlab_coco.json";

        document.body.appendChild(link);

        link.click();

        link.remove();

        URL.revokeObjectURL(url);

        elements.exportMessage.textContent =
            "COCO dataset exported successfully.";

        showToast("COCO JSON downloaded.");

    } catch (error) {

        elements.exportMessage.textContent =
            error.message;

        showToast(error.message, "error");
    }
}


if (elements.exportButton) {
    elements.exportButton.addEventListener(
        "click",
        exportCOCO
    );
}

if (elements.studioExportButton) {
    elements.studioExportButton.addEventListener(
        "click",
        exportCOCO
    );
}


// ---------- DASHBOARD STATISTICS ----------

async function updateDashboard() {

    try {

        if (elements.totalImages) {

            elements.totalImages.textContent =
                images.length;
        }

        const statistics = await apiRequest(
            "/api/statistics"
        );

        if (elements.totalImages) {

            elements.totalImages.textContent =
                statistics.total_images;
        }

        if (elements.totalAnnotations) {

            elements.totalAnnotations.textContent =
                statistics.total_annotations;
        }

    } catch (error) {

        console.error("Dashboard update error:", error);
    }
}




// ==================================================
// SAVED ANNOTATIONS PAGE
// ==================================================

let savedAnnotations = [];
let savedAnnotationFilter = "all";
let savedAnnotationSearch = "";


async function loadSavedAnnotations() {

    const container = document.getElementById(
        "saved-annotation-list"
    );

    const summary = document.getElementById(
        "saved-annotation-summary"
    );

    if (!container) return;

    container.innerHTML = `
        <div class="empty-state">
            Loading saved annotations...
        </div>
    `;

    try {

        const result = await apiRequest("/api/annotations");

        savedAnnotations = Array.isArray(result) ? result : [];

        renderSavedAnnotations();

    } catch (error) {

        console.error("Saved annotations loading error:", error);

        container.innerHTML = `
            <div class="empty-state">
                <h3>Could not load annotations</h3>
                <p>${escapeHTML(error.message)}</p>
            </div>
        `;

        if (summary) {
            summary.textContent = "Unable to load annotations.";
        }
    }
}


function renderSavedAnnotations() {

    const container = document.getElementById(
        "saved-annotation-list"
    );

    const summary = document.getElementById(
        "saved-annotation-summary"
    );

    if (!container) return;

    const filtered = savedAnnotations.filter(annotation => {

        const source = (annotation.source || "manual").toLowerCase();

        const matchesSource =
            savedAnnotationFilter === "all" ||
            source === savedAnnotationFilter;

        const searchText = (
            savedAnnotationSearch
        ).toLowerCase();

        const matchesSearch =
            !searchText ||
            String(annotation.image_filename || "")
                .toLowerCase().includes(searchText) ||
            String(annotation.label || "")
                .toLowerCase().includes(searchText);

        return matchesSource && matchesSearch;
    });

    if (summary) {

        summary.textContent =
            `${filtered.length} annotation(s) shown · ` +
            `${savedAnnotations.length} saved in total`;
    }

    if (!filtered.length) {

        container.innerHTML = `
            <div class="empty-state">
                <h3>No annotations found</h3>
                <p>Try changing your search or filter.</p>
            </div>
        `;

        return;
    }

    container.innerHTML = "";

    filtered.forEach(annotation => {

        const card = document.createElement("article");

        card.className = "saved-annotation-card";

        const source = (
            annotation.source || "manual"
        ).toLowerCase();

        const confidence =
            annotation.confidence == null
                ? "Not available"
                : `${(
                    Number(annotation.confidence) * 100
                ).toFixed(1)}%`;

        const imageURL = appURL(
            `/api/images/${annotation.image_id}/file`
        );

        card.innerHTML = `
            <div class="saved-annotation-preview">

                <img
                    src="${imageURL}"
                    alt="${escapeHTML(annotation.image_filename)}"
                    loading="lazy"
                >

            </div>

            <div class="saved-annotation-details">

                <span class="saved-annotation-source ${source}">
                    ${escapeHTML(source.toUpperCase())}
                </span>

                <h3>${escapeHTML(annotation.label)}</h3>

                <p class="saved-annotation-filename">
                    ${escapeHTML(annotation.image_filename)}
                </p>

                <div class="saved-annotation-meta">

                    <span>Confidence: ${confidence}</span>

                    <span>ID: ${annotation.id}</span>

                </div>

                <button
                    type="button"
                    class="primary-button saved-annotation-open"
                    data-annotation-id="${annotation.id}">
                    Open in Studio →
                </button>

            </div>
        `;

        container.appendChild(card);
    });
}


async function openSavedAnnotation(annotationId) {

    const annotation = savedAnnotations.find(
        item => Number(item.id) === Number(annotationId)
    );

    if (!annotation) {

        showToast("Annotation not found.", "error");

        return;
    }

    try {

        let image = images.find(
            item => Number(item.id) === Number(annotation.image_id)
        );

        // The image may not be in the currently loaded library page.
        // The annotation response already contains the required details.
        if (!image) {

            image = {
                id: annotation.image_id,
                filename: annotation.image_filename
            };
        }

        navigateTo("studio");

        selectImage(image, annotation.id);

    } catch (error) {

        console.error("Could not open saved annotation:", error);

        showToast("Could not open annotation.", "error");
    }
}


// Dashboard card click and keyboard support.
const savedAnnotationsCard = document.getElementById(
    "saved-annotations-card"
);

if (savedAnnotationsCard) {

    savedAnnotationsCard.addEventListener("click", async () => {

        navigateTo("saved-annotations");

        await loadSavedAnnotations();
    });

    savedAnnotationsCard.addEventListener("keydown", async event => {

        if (event.key === "Enter" || event.key === " ") {

            event.preventDefault();

            navigateTo("saved-annotations");

            await loadSavedAnnotations();
        }
    });
}


// Search.
const savedAnnotationSearchInput = document.getElementById(
    "saved-annotation-search"
);

if (savedAnnotationSearchInput) {

    savedAnnotationSearchInput.addEventListener("input", event => {

        savedAnnotationSearch = event.target.value.trim();

        renderSavedAnnotations();
    });
}


// Source filter.
const savedAnnotationFilterInput = document.getElementById(
    "saved-annotation-filter"
);

if (savedAnnotationFilterInput) {

    savedAnnotationFilterInput.addEventListener("change", event => {

        savedAnnotationFilter = event.target.value || "all";

        renderSavedAnnotations();
    });
}


// Open annotation buttons.
const savedAnnotationList = document.getElementById(
    "saved-annotation-list"
);

if (savedAnnotationList) {

    savedAnnotationList.addEventListener("click", event => {

        const button = event.target.closest(
            ".saved-annotation-open"
        );

        if (!button) return;

        openSavedAnnotation(
            Number(button.dataset.annotationId)
        );
    });
}


// ---------- INITIALIZE APPLICATION ----------

async function initializeVisionLab() {

    setTool("select");

    await loadImages();

    await updateDashboard();

    navigateTo("overview");

    console.log(
        "VisionLab frontend initialized successfully."
    );
}


initializeVisionLab();
