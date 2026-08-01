/* ==================== 全局状态 ==================== */
const state = {
    styles: [],
    categories: [],
    selectedStyle: "cg_thick_paint",
    compositions: {},
    lightings: {},
    refImages: [],
    generateMode: "single",
    provider: "ark",
    ratios: {},
    providers: [],
};

/* ==================== API 工具 ==================== */
async function api(url, options = {}) {
    const resp = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        ...options,
    });
    const data = await resp.json();
    if (!resp.ok) {
        throw new Error(data.detail || `请求失败 (${resp.status})`);
    }
    return data;
}

async function uploadFile(file) {
    const formData = new FormData();
    formData.append("file", file);
    const resp = await fetch("/api/upload", { method: "POST", body: formData });
    const data = await resp.json();
    if (!resp.ok) {
        throw new Error(data.detail || "上传失败");
    }
    return data;
}

/* ==================== Toast 通知 ==================== */
function toast(message, type = "info", duration = 3000) {
    const el = document.getElementById("toast");
    el.textContent = message;
    el.className = `toast ${type}`;
    el.classList.remove("hidden");
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => el.classList.add("hidden"), duration);
}

/* ==================== 加载状态 ==================== */
function setLoading(loading, text = "正在生成图片...") {
    const overlay = document.getElementById("loadingOverlay");
    if (loading) {
        document.querySelector(".loading-text").textContent = text;
        overlay.classList.remove("hidden");
    } else {
        overlay.classList.add("hidden");
    }
}

/* ==================== 风格预设 ==================== */
async function loadStyles() {
    try {
        const data = await api("/api/styles");
        state.styles = data.styles;
        state.categories = data.categories;

        const filter = document.getElementById("categoryFilter");
        state.categories.forEach((cat) => {
            const opt = document.createElement("option");
            opt.value = cat;
            opt.textContent = cat;
            filter.appendChild(opt);
        });

        renderStyles();
    } catch (e) {
        toast(`加载风格失败: ${e.message}`, "error");
    }
}

function renderStyles() {
    const grid = document.getElementById("styleGrid");
    const filter = document.getElementById("categoryFilter").value;
    grid.innerHTML = "";

    const filtered = filter
        ? state.styles.filter((s) => s.category === filter)
        : state.styles;

    filtered.forEach((style) => {
        const card = document.createElement("div");
        card.className = `style-card${style.id === state.selectedStyle ? " active" : ""}`;
        card.dataset.styleId = style.id;

        const tags = style.tags
            .map((t) => `<span class="style-tag">${t}</span>`)
            .join("");

        card.innerHTML = `
            <div class="style-card-name">${style.name}</div>
            <div class="style-card-desc">${style.description}</div>
            ${tags ? `<div class="style-card-tags">${tags}</div>` : ""}
        `;

        card.addEventListener("click", () => selectStyle(style.id));
        grid.appendChild(card);
    });
}

function selectStyle(styleId) {
    state.selectedStyle = styleId;
    document.querySelectorAll(".style-card").forEach((c) => {
        c.classList.toggle("active", c.dataset.styleId === styleId);
    });
}

/* ==================== 构图/光线预设 ==================== */
async function loadPresets() {
    try {
        const [compData, lightData] = await Promise.all([
            api("/api/compositions"),
            api("/api/lightings"),
        ]);
        state.compositions = compData.compositions;
        state.lightings = lightData.lightings;

        const compSelect = document.getElementById("compositionSelect");
        Object.entries(state.compositions).forEach(([key, val]) => {
            const opt = document.createElement("option");
            opt.value = key;
            opt.textContent = val;
            compSelect.appendChild(opt);
        });

        const lightSelect = document.getElementById("lightingSelect");
        Object.entries(state.lightings).forEach(([key, val]) => {
            const opt = document.createElement("option");
            opt.value = key;
            opt.textContent = val;
            lightSelect.appendChild(opt);
        });
    } catch (e) {
        console.error("加载预设失败:", e);
    }
}

/* ==================== 提示词输入 ==================== */
function initPromptInput() {
    const input = document.getElementById("promptInput");
    const count = document.getElementById("promptCount");

    input.addEventListener("input", () => {
        count.textContent = `${input.value.length} 字`;
    });

    document.getElementById("btnExample").addEventListener("click", () => {
        const style = state.styles.find((s) => s.id === state.selectedStyle);
        if (style && style.example_prompt) {
            input.value = style.example_prompt;
            input.dispatchEvent(new Event("input"));
        }
    });
}

/* ==================== 高级设置 ==================== */
function initAdvancedSettings() {
    const btn = document.getElementById("btnToggleAdvanced");
    const panel = document.getElementById("advancedSettings");

    btn.addEventListener("click", () => {
        panel.classList.toggle("hidden");
        btn.textContent = panel.classList.contains("hidden") ? "展开" : "收起";
    });
}

/* ==================== 参考图片管理 ==================== */
function initReferenceImages() {
    const uploadArea = document.getElementById("refUploadArea");
    const fileInput = document.getElementById("refFileInput");

    fileInput.addEventListener("change", async (e) => {
        const files = Array.from(e.target.files);
        for (const file of files) {
            if (state.refImages.length >= 14) {
                toast("最多只能添加 14 张参考图片", "error");
                break;
            }
            try {
                const result = await uploadFile(file);
                state.refImages.push({
                    path: result.path,
                    url: result.url,
                    name: result.filename,
                });
            } catch (e) {
                toast(`上传失败: ${e.message}`, "error");
            }
        }
        renderRefThumbnails();
        fileInput.value = "";
    });

    uploadArea.addEventListener("dragover", (e) => {
        e.preventDefault();
        uploadArea.classList.add("dragover");
    });

    uploadArea.addEventListener("dragleave", () => {
        uploadArea.classList.remove("dragover");
    });

    uploadArea.addEventListener("drop", async (e) => {
        e.preventDefault();
        uploadArea.classList.remove("dragover");
        const files = Array.from(e.dataTransfer.files).filter((f) =>
            f.type.startsWith("image/")
        );
        for (const file of files) {
            if (state.refImages.length >= 14) {
                toast("最多只能添加 14 张参考图片", "error");
                break;
            }
            try {
                const result = await uploadFile(file);
                state.refImages.push({
                    path: result.path,
                    url: result.url,
                    name: result.filename,
                });
            } catch (e) {
                toast(`上传失败: ${e.message}`, "error");
            }
        }
        renderRefThumbnails();
    });

    document.getElementById("btnAddUrl").addEventListener("click", addRefUrl);
    document.getElementById("refUrlInput").addEventListener("keydown", (e) => {
        if (e.key === "Enter") addRefUrl();
    });
}

function addRefUrl() {
    const input = document.getElementById("refUrlInput");
    const url = input.value.trim();
    if (!url) return;

    if (state.refImages.length >= 14) {
        toast("最多只能添加 14 张参考图片", "error");
        return;
    }

    state.refImages.push({ path: url, url: url, name: url.split("/").pop() });
    input.value = "";
    renderRefThumbnails();
}

function removeRefImage(index) {
    state.refImages.splice(index, 1);
    renderRefThumbnails();
}

function renderRefThumbnails() {
    const container = document.getElementById("refThumbnails");
    const badge = document.getElementById("refCountBadge");
    badge.textContent = state.refImages.length;

    if (state.refImages.length === 0) {
        container.classList.add("hidden");
        container.innerHTML = "";
        return;
    }

    container.classList.remove("hidden");
    container.innerHTML = "";

    state.refImages.forEach((img, idx) => {
        const thumb = document.createElement("div");
        thumb.className = "ref-thumbnail";
        thumb.innerHTML = `
            <img src="${img.url}" alt="" loading="lazy"
                 onerror="this.src='data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%2256%22 height=%2256%22><rect width=%2256%22 height=%2256%22 fill=%22%2322222e%22/><text x=%2228%22 y=%2230%22 fill=%22%236b6b85%22 font-size=%2210%22 text-anchor=%22middle%22>URL</text></svg>'">
            <button class="ref-thumbnail-remove" title="移除">&times;</button>
        `;
        thumb.querySelector(".ref-thumbnail-remove").addEventListener("click", (e) => {
            e.stopPropagation();
            removeRefImage(idx);
        });
        container.appendChild(thumb);
    });

    updateMaxImagesHint();
}

function getReferenceImages() {
    if (state.refImages.length === 0) return null;
    if (state.refImages.length === 1) return state.refImages[0].path;
    return state.refImages.map((img) => img.path);
}

function updateMaxImagesHint() {
    const refCount = state.refImages.length;
    const hint = document.getElementById("maxImagesHint");
    const input = document.getElementById("maxImagesInput");
    if (refCount > 0) {
        const maxAllowed = 15 - refCount;
        hint.textContent = `(参考图${refCount}张 + 生成图 ≤ ${maxAllowed}张)`;
        if (parseInt(input.value) > maxAllowed) {
            input.value = maxAllowed;
        }
        input.max = maxAllowed;
    } else {
        hint.textContent = "(最多生成 15 张)";
        input.max = 15;
    }
}

/* ==================== 生成引擎切换 ==================== */
function initProviderToggle() {
    document.querySelectorAll(".provider-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            const provider = btn.dataset.provider;
            switchProvider(provider);
        });
    });
}

async function loadProviders() {
    try {
        const data = await api("/api/providers");
        state.providers = data.providers;

        const hasArk = state.providers.some((p) => p.id === "ark");
        const hasAgnes = state.providers.some((p) => p.id === "agnes");

        document.querySelector('[data-provider="ark"]').style.display = hasArk ? "" : "none";
        document.querySelector('[data-provider="agnes"]').style.display = hasAgnes ? "" : "none";

        if (!hasArk && hasAgnes) {
            switchProvider("agnes");
        }
    } catch (e) {
        console.error("加载 Provider 失败:", e);
    }
}

async function loadRatios() {
    try {
        const data = await api("/api/ratios");
        state.ratios = data.ratios;

        const select = document.getElementById("ratioSelect");
        Object.entries(state.ratios).forEach(([key, val]) => {
            const opt = document.createElement("option");
            opt.value = key;
            opt.textContent = val;
            select.appendChild(opt);
        });
    } catch (e) {
        console.error("加载宽高比失败:", e);
    }
}

function switchProvider(provider) {
    state.provider = provider;

    document.querySelectorAll(".provider-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.provider === provider);
    });

    const isAgnes = provider === "agnes";

    document.querySelectorAll(".agnes-only").forEach((el) => {
        el.classList.toggle("hidden", !isAgnes);
    });

    document.querySelectorAll(".agnes-only-opt").forEach((opt) => {
        opt.classList.toggle("hidden", !isAgnes);
    });

    document.querySelectorAll(".ark-only").forEach((el) => {
        el.classList.toggle("hidden", isAgnes);
    });

    const modeSequence = document.getElementById("modeSequence");
    const maxImages = document.getElementById("maxImagesInput");
    if (isAgnes) {
        if (state.generateMode === "sequence") {
            switchGenerateMode("single");
        }
        modeSequence.disabled = true;
        modeSequence.style.opacity = "0.4";
        modeSequence.style.cursor = "not-allowed";
        modeSequence.title = "Agnes 不支持组图生成";
    } else {
        modeSequence.disabled = false;
        modeSequence.style.opacity = "";
        modeSequence.style.cursor = "";
        modeSequence.title = "";
        maxImages.max = 15;
    }
}

/* ==================== 生成模式切换 ==================== */
function switchGenerateMode(mode) {
    state.generateMode = mode;

    document.querySelectorAll(".mode-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.mode === mode);
    });

    const seqSettings = document.getElementById("sequenceSettings");
    const batchBtn = document.getElementById("btnBatch");
    const genText = document.getElementById("generateBtnText");

    if (mode === "sequence") {
        seqSettings.classList.remove("hidden");
        batchBtn.classList.add("hidden");
        genText.textContent = "生成组图";
    } else {
        seqSettings.classList.add("hidden");
        batchBtn.classList.remove("hidden");
        genText.textContent = "生成图片";
    }
}

function initModeToggle() {
    document.querySelectorAll(".mode-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            switchGenerateMode(btn.dataset.mode);
        });
    });
}

/* ==================== 收集生成参数 ==================== */
function collectParams() {
    const prompt = document.getElementById("promptInput").value.trim();
    if (!prompt) {
        toast("请输入提示词", "error");
        return null;
    }

    return {
        user_prompt: prompt,
        style_id: state.selectedStyle,
        provider: state.provider,
        size: document.getElementById("sizeSelect").value || null,
        ratio: state.provider === "agnes"
            ? (document.getElementById("ratioSelect").value || null)
            : null,
        output_format: state.provider === "agnes"
            ? null
            : (document.getElementById("formatSelect").value || null),
        composition: document.getElementById("compositionSelect").value || null,
        lighting: document.getElementById("lightingSelect").value || null,
        custom_suffix: document.getElementById("customSuffix").value.trim(),
        quality_boost: document.getElementById("qualityBoost").checked,
        watermark: state.provider === "agnes"
            ? null
            : (document.getElementById("watermark").checked || null),
        reference_images: getReferenceImages(),
    };
}

/* ==================== 图片生成 ==================== */
async function generate() {
    const params = collectParams();
    if (!params) return;

    if (state.generateMode === "sequence") {
        await generateSequence(params);
    } else {
        await generateSingle(params);
    }
}

async function generateSingle(params) {
    setLoading(true);
    document.getElementById("sequenceResults").classList.add("hidden");
    try {
        const result = await api("/api/generate", {
            method: "POST",
            body: JSON.stringify(params),
        });
        showPreview(result);
        toast("图片生成成功！", "success");
    } catch (e) {
        toast(`生成失败: ${e.message}`, "error", 5000);
    } finally {
        setLoading(false);
    }
}

async function generateSequence(params) {
    const maxImages = parseInt(document.getElementById("maxImagesInput").value) || 3;
    setLoading(true, `正在生成组图 (最多 ${maxImages} 张)...`);
    document.getElementById("sequenceResults").classList.add("hidden");
    document.getElementById("batchResults").classList.add("hidden");

    try {
        const data = await api("/api/generate/sequence", {
            method: "POST",
            body: JSON.stringify({ ...params, max_images: maxImages }),
        });

        showSequenceResults(data);
        const successCount = data.results.filter((r) => r.status === "success").length;
        toast(`组图生成完成: ${successCount}/${data.total} 张成功`, "success");
    } catch (e) {
        toast(`组图生成失败: ${e.message}`, "error", 5000);
    } finally {
        setLoading(false);
    }
}

async function generateBatch() {
    const params = collectParams();
    if (!params) return;

    setLoading(true, "正在批量生成 4 张图片...");
    document.getElementById("batchResults").classList.add("hidden");
    document.getElementById("batchResults").innerHTML = "";

    try {
        const data = await api("/api/generate/batch", {
            method: "POST",
            body: JSON.stringify({ ...params, count: 4 }),
        });

        const batchDiv = document.getElementById("batchResults");
        batchDiv.classList.remove("hidden");

        data.results.forEach((r) => {
            const item = document.createElement("div");
            item.className = "batch-item";
            if (r.status === "success" && r.filename) {
                item.innerHTML = `<img src="/api/images/${r.filename}" alt="" loading="lazy">`;
                item.addEventListener("click", () => showImageModal(`/api/images/${r.filename}`));
            } else {
                item.innerHTML = `<div class="batch-item-failed">生成失败</div>`;
            }
            batchDiv.appendChild(item);
        });

        const successCount = data.results.filter((r) => r.status === "success").length;
        toast(`批量生成完成: ${successCount}/4 张成功`, "success");
    } catch (e) {
        toast(`批量生成失败: ${e.message}`, "error", 5000);
    } finally {
        setLoading(false);
    }
}

/* ==================== 预览展示 ==================== */
function showPreview(result) {
    const area = document.getElementById("previewArea");

    if (result.status === "failed") {
        area.innerHTML = `
            <div class="preview-placeholder">
                <p style="color: var(--danger)">生成失败: ${result.error || "未知错误"}</p>
            </div>
        `;
        return;
    }

    const imgUrl = `/api/images/${result.filename}`;
    area.innerHTML = `
        <div class="preview-image-wrapper">
            <img class="preview-image" src="${imgUrl}" alt="生成结果" id="previewImg">
            <div class="preview-info">
                <div class="preview-meta">
                    <div class="preview-meta-style">${result.style_name} · ${result.size}</div>
                    <div class="preview-meta-prompt">${escapeHtml(result.prompt)}</div>
                </div>
                <div class="preview-actions">
                    <a class="btn-action" href="${imgUrl}" download="${result.filename}">下载</a>
                    <button class="btn-action" onclick="showImageModal('${imgUrl}')">放大</button>
                </div>
            </div>
        </div>
    `;

    document.getElementById("previewImg").addEventListener("click", () => {
        showImageModal(imgUrl);
    });
}

function showSequenceResults(data) {
    const container = document.getElementById("sequenceResults");
    const grid = document.getElementById("sequenceGrid");
    const meta = document.getElementById("sequenceMeta");

    container.classList.remove("hidden");
    grid.innerHTML = "";

    const successCount = data.results.filter((r) => r.status === "success").length;
    meta.textContent = `${successCount}/${data.total} 张成功`;

    data.results.forEach((r, idx) => {
        const item = document.createElement("div");
        item.className = "sequence-item";

        if (r.status === "success" && r.filename) {
            const imgUrl = `/api/images/${r.filename}`;
            item.innerHTML = `
                <img src="${imgUrl}" alt="" loading="lazy">
                <div class="sequence-item-index">${idx + 1}</div>
                <div class="sequence-item-actions">
                    <a class="btn-action" href="${imgUrl}" download="${r.filename}">下载</a>
                    <button class="btn-action" onclick="showImageModal('${imgUrl}')">放大</button>
                </div>
            `;
            item.addEventListener("click", () => showImageModal(imgUrl));
        } else {
            item.innerHTML = `
                <div class="sequence-item-index">${idx + 1}</div>
                <div class="sequence-item-failed">生成失败<br>${escapeHtml(r.error || "")}</div>
            `;
        }

        grid.appendChild(item);
    });
}

/* ==================== 提示词预览 ==================== */
async function previewPrompt() {
    const params = collectParams();
    if (!params) return;

    try {
        const data = await api("/api/preview-prompt", {
            method: "POST",
            body: JSON.stringify(params),
        });
        document.getElementById("promptPreviewText").textContent = data.full_prompt;
        showModal("promptModal");
    } catch (e) {
        toast(`预览失败: ${e.message}`, "error");
    }
}

/* ==================== 历史记录 ==================== */
async function loadHistory() {
    try {
        const data = await api("/api/history?limit=50");
        const list = document.getElementById("historyList");

        if (!data.history.length) {
            list.innerHTML = `<div class="history-empty">暂无生成记录</div>`;
            return;
        }

        list.innerHTML = "";
        data.history.forEach((item) => {
            const div = document.createElement("div");
            div.className = "history-item";

            const imgHtml = item.filename
                ? `<img class="history-item-img" src="/api/images/${item.filename}" alt="">`
                : `<div class="history-item-img" style="display:flex;align-items:center;justify-content:center;color:var(--danger)">✕</div>`;

            const time = new Date(item.created_at).toLocaleString("zh-CN");
            const seqTag = item.sequential ? `<span class="style-tag" style="background:var(--accent-light);color:var(--accent)">组图</span>` : "";

            div.innerHTML = `
                ${imgHtml}
                <div class="history-item-info">
                    <div class="history-item-prompt">${escapeHtml(item.prompt)}</div>
                    <div class="history-item-meta">
                        <span>${item.style_name}</span>
                        <span>·</span>
                        <span>${item.size}</span>
                        <span>·</span>
                        <span>${time}</span>
                        ${seqTag}
                    </div>
                </div>
                <div class="history-item-actions">
                    ${item.filename ? `<a class="btn-action" href="/api/images/${item.filename}" download>下载</a>` : ""}
                    <button class="btn-action" style="color:var(--danger)" onclick="deleteHistory('${item.id}')">删除</button>
                </div>
            `;

            if (item.filename) {
                div.querySelector(".history-item-img").addEventListener("click", () => {
                    showImageModal(`/api/images/${item.filename}`);
                });
            }

            list.appendChild(div);
        });
    } catch (e) {
        toast(`加载历史失败: ${e.message}`, "error");
    }
}

async function deleteHistory(id) {
    try {
        await api(`/api/history/${id}`, { method: "DELETE" });
        toast("已删除", "success");
        loadHistory();
    } catch (e) {
        toast(`删除失败: ${e.message}`, "error");
    }
}

async function clearHistory() {
    if (!confirm("确定清空所有历史记录？此操作不可撤销。")) return;
    try {
        await api("/api/history", { method: "DELETE" });
        toast("已清空全部历史", "success");
        loadHistory();
    } catch (e) {
        toast(`清空失败: ${e.message}`, "error");
    }
}

/* ==================== 风格配置 ==================== */
function createProfile() {
    const params = collectParams();
    if (!params) return;

    const name = document.getElementById("profileName").value.trim() || "我的风格配置";
    const profile = {
        name,
        style_id: params.style_id,
        composition: params.composition,
        lighting: params.lighting,
        custom_suffix: params.custom_suffix,
        quality_boost: params.quality_boost,
    };

    document.getElementById("profileJson").textContent = JSON.stringify(profile, null, 2);
}

/* ==================== Modal 工具 ==================== */
function showModal(id) {
    document.getElementById(id).classList.remove("hidden");
}

function hideModal(id) {
    document.getElementById(id).classList.add("hidden");
}

function showImageModal(src) {
    document.getElementById("modalImage").src = src;
    showModal("imageModal");
}

/* ==================== 工具函数 ==================== */
function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        toast("已复制到剪贴板", "success");
    } catch {
        toast("复制失败，请手动选择复制", "error");
    }
}

/* ==================== 事件绑定 ==================== */
function initEvents() {
    document.getElementById("categoryFilter").addEventListener("change", renderStyles);
    document.getElementById("btnGenerate").addEventListener("click", generate);
    document.getElementById("btnBatch").addEventListener("click", generateBatch);
    document.getElementById("btnPreview").addEventListener("click", previewPrompt);

    document.getElementById("btnHistory").addEventListener("click", () => {
        loadHistory();
        showModal("historyModal");
    });

    document.getElementById("btnClearHistory").addEventListener("click", clearHistory);

    document.getElementById("btnProfile").addEventListener("click", () => {
        showModal("profileModal");
    });

    document.getElementById("btnCreateProfile").addEventListener("click", createProfile);

    document.getElementById("btnCopyProfile").addEventListener("click", () => {
        const text = document.getElementById("profileJson").textContent;
        if (text) copyToClipboard(text);
    });

    document.getElementById("btnCopyPrompt").addEventListener("click", () => {
        const text = document.getElementById("promptPreviewText").textContent;
        copyToClipboard(text);
    });

    document.querySelectorAll("[data-close]").forEach((el) => {
        el.addEventListener("click", () => {
            el.closest(".modal").classList.add("hidden");
        });
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            document.querySelectorAll(".modal:not(.hidden)").forEach((m) => {
                m.classList.add("hidden");
            });
        }
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
            generate();
        }
    });

    window.deleteHistory = deleteHistory;
    window.showImageModal = showImageModal;
}

/* ==================== 初始化 ==================== */
async function init() {
    initEvents();
    initPromptInput();
    initAdvancedSettings();
    initReferenceImages();
    initProviderToggle();
    initModeToggle();
    await loadStyles();
    await loadPresets();
    await loadProviders();
    await loadRatios();
}

init();
