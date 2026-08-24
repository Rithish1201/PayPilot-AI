/**
 * PayPilot AI — Comprehensive Full-Stack Frontend Application
 * Handles Shop view, AI Assistant, 14-point Payment Guard, Razorpay Test Checkout,
 * Merchant Growth Intelligence, AI Campaigns, Audit Trail, and Architecture views.
 */

(function () {
    "use strict";

    // ─── Global State ───────────────────────────────────────────────
    const state = {
        currentView: "shop",
        products: [],
        selectedProductIdsForCompare: new Set(),
        cart: { items: [], total: 0, item_count: 0 },
        isLoading: false,
        paymentMode: "demo",
        agentOnline: false,
        activeAuditCategory: "all",
    };

    // ─── DOM Selectors ──────────────────────────────────────────────
    const $ = (sel) => document.querySelector(sel);
    const $$ = (sel) => document.querySelectorAll(sel);

    // Nav Switcher
    const navTabs = $$(".nav-tab");
    const viewPanels = $$(".view-panel");
    const modeBadge = $("#modeBadge");
    const modeText = $("#modeText");
    const agentStatus = $("#agentStatus");
    const newSessionBtn = $("#newSessionBtn");

    // Shop Elements
    const chatMessages = $("#chatMessages");
    const chatForm = $("#chatForm");
    const chatInput = $("#chatInput");
    const sendBtn = $("#sendBtn");
    const typingIndicator = $("#typingIndicator");
    const clearChatBtn = $("#clearChatBtn");
    const toggleTraceBtn = $("#toggleTraceBtn");
    const agentTraceBox = $("#agentTraceBox");
    const closeTraceBtn = $("#closeTraceBtn");
    const traceList = $("#traceList");

    const productsGrid = $("#productsGrid");
    const productCountBadge = $("#productCountBadge");
    const productSearchInput = $("#productSearchInput");
    const categoryFilter = $("#categoryFilter");
    const sortFilter = $("#sortFilter");
    const compareSelectedBtn = $("#compareSelectedBtn");
    const compareCount = $("#compareCount");

    const cartItems = $("#cartItems");
    const cartCount = $("#cartCount");
    const cartTotal = $("#cartTotal");
    const cartFooter = $("#cartFooter");
    const checkoutBtn = $("#checkoutBtn");
    const demoMismatchBtn = $("#demoMismatchBtn");

    const auditEvents = $("#auditEvents");
    const fullAuditEvents = $("#fullAuditEvents");
    const auditFilterChips = $$(".filter-chip");
    const auditActorFilter = $("#auditActorFilter");
    const auditCategoryFilter = $("#auditCategoryFilter");

    // Merchant Elements
    const refreshMerchantBtn = $("#refreshMerchantBtn");
    const exportOrdersBtn = $("#exportOrdersBtn");
    const exportAuditBtn = $("#exportAuditBtn");
    const openCreateCampaignBtn = $("#openCreateCampaignBtn");
    const createCampaignForm = $("#createCampaignForm");
    const merchantAskForm = $("#merchantAskForm");
    const merchantAskInput = $("#merchantAskInput");
    const merchantInsightResponse = $("#merchantInsightResponse");

    // Modals
    const paymentModal = $("#paymentModal");
    const paymentModalTitle = $("#paymentModalTitle");
    const paymentModalBody = $("#paymentModalBody");
    const closePaymentModal = $("#closePaymentModal");

    const guardModal = $("#guardModal");
    const guardModalBody = $("#guardModalBody");
    const closeGuardModal = $("#closeGuardModal");

    const compareModal = $("#compareModal");
    const compareModalBody = $("#compareModalBody");
    const closeCompareModal = $("#closeCompareModal");

    const whyModal = $("#whyModal");
    const whyModalBody = $("#whyModalBody");
    const closeWhyModal = $("#closeWhyModal");

    const createCampaignModal = $("#createCampaignModal");
    const closeCreateCampaignModal = $("#closeCreateCampaignModal");

    // ─── Initialization ─────────────────────────────────────────────
    async function init() {
        bindNavigation();
        bindModals();
        bindShopEvents();
        bindMerchantEvents();

        await checkHealth();
        await loadProducts();
        await loadCart();
        await loadAudit("all");
    }

    async function checkHealth() {
        try {
            const res = await fetch("/api/health");
            const data = await res.json();
            state.paymentMode = data.payment_mode || "demo";
            state.agentOnline = data.agent_online || false;

            modeBadge.className = `mode-badge ${state.paymentMode}`;
            modeText.textContent = (state.paymentMode === "razorpay_test" || state.paymentMode === "test")
                ? "Razorpay Test Mode"
                : "Demo Payment Mode";

            const statusDot = agentStatus.querySelector(".status-dot");
            if (state.agentOnline) {
                statusDot.className = "status-dot online";
                agentStatus.querySelector("span:last-child").textContent = "Agent Online";
            } else {
                statusDot.className = "status-dot offline";
                agentStatus.querySelector("span:last-child").textContent = "Agent Offline";
            }
        } catch (e) {
            console.error("Health check failed:", e);
        }
    }

    // ─── View Switching ─────────────────────────────────────────────
    function bindNavigation() {
        navTabs.forEach((tab) => {
            tab.addEventListener("click", () => {
                const targetView = tab.dataset.view;
                switchView(targetView);
            });
        });

        newSessionBtn.addEventListener("click", async () => {
            if (confirm("Start a new shopping session? Current cart and chat will reset while merchant metrics remain saved.")) {
                try {
                    const res = await fetch("/api/session/new", { method: "POST" });
                    const data = await res.json();
                    if (data.success) {
                        showToast("New shopping session started!", "success");
                        chatMessages.innerHTML = `
                            <div class="message assistant">
                                <div class="message-avatar">🤖</div>
                                <div class="message-content">
                                    <p>Welcome to <strong>PayPilot AI</strong>! I'm your shopping assistant. How can I help you find fitness gear today?</p>
                                </div>
                            </div>
                        `;
                        await loadCart();
                        await loadAudit("all");
                    }
                } catch (e) {
                    showToast("Failed to create new session", "error");
                }
            }
        });
    }

    function switchView(viewName) {
        state.currentView = viewName;
        navTabs.forEach((t) => t.classList.toggle("active", t.dataset.view === viewName));
        viewPanels.forEach((p) => p.classList.toggle("active", p.id === `view${capitalize(viewName)}`));

        if (viewName === "merchant") {
            loadMerchantDashboard();
        } else if (viewName === "audit") {
            loadFullAudit();
        }
    }

    function capitalize(str) {
        return str.charAt(0).toUpperCase() + str.slice(1);
    }

    // ─── Products Catalog & Comparison ──────────────────────────────
    async function loadProducts() {
        try {
            const query = productSearchInput.value.trim();
            const category = categoryFilter.value;
            const sort = sortFilter.value;

            let url = `/api/products?sort=${encodeURIComponent(sort)}`;
            if (query) url += `&q=${encodeURIComponent(query)}`;
            if (category) url += `&category=${encodeURIComponent(category)}`;

            const res = await fetch(url);
            const data = await res.json();
            state.products = data.products || [];
            productCountBadge.textContent = `${state.products.length} items`;
            renderProducts();
        } catch (e) {
            console.error("Failed to load products:", e);
        }
    }

    function renderProducts() {
        if (!state.products.length) {
            productsGrid.innerHTML = `<div class="empty-cart" style="grid-column: 1/-1;"><p class="text-muted">No products found matching criteria.</p></div>`;
            return;
        }

        productsGrid.innerHTML = state.products.map((p) => {
            const isCompared = state.selectedProductIdsForCompare.has(p.id);
            const isOutOfStock = p.stock <= 0;
            const icon = getCategoryIcon(p.category);

            return `
                <div class="product-card ${isOutOfStock ? 'out-of-stock' : ''}" data-product-id="${p.id}">
                    <div class="card-top-bar">
                        <span class="product-category">${escapeHtml(p.category)}</span>
                        <label style="font-size: 0.68rem; color: var(--text-muted); cursor: pointer; display: flex; align-items: center; gap: 3px;">
                            <input type="checkbox" onchange="window.toggleProductCompare(${p.id}, this.checked)" ${isCompared ? 'checked' : ''}> Compare
                        </label>
                    </div>
                    <div class="product-image">${icon}</div>
                    <div class="product-name">${escapeHtml(p.name)}</div>
                    <div class="product-description">${escapeHtml(p.description)}</div>
                    <div class="product-meta">
                        <div class="product-price">₹${p.price.toLocaleString("en-IN")}</div>
                        <div class="product-rating">
                            <span class="star">★</span> ${p.rating} <span style="font-size: 0.65rem; color: var(--text-muted);">(${p.rating_count || 50})</span>
                        </div>
                    </div>
                    <div style="font-size: 0.68rem; color: ${p.stock <= 5 ? 'var(--danger)' : 'var(--text-muted)'}; margin-top: 4px;">
                        ${isOutOfStock ? '🔴 Out of Stock' : (p.stock <= 10 ? `⚠️ Low Stock (${p.stock} left)` : `✓ ${p.stock} in stock`)}
                    </div>
                    <div class="product-card-footer">
                        <button class="btn-add-cart" onclick="window.addToCart(${p.id}, 'DIRECT')" ${isOutOfStock ? 'disabled' : ''}>
                            ${isOutOfStock ? 'Sold Out' : 'Add to Cart'}
                        </button>
                        <button class="btn-why-score" onclick="window.showWhyProductScore(${p.id})" title="View Explainable Score Breakdown">💡 Why?</button>
                    </div>
                </div>
            `;
        }).join("");
    }

    function getCategoryIcon(category) {
        if (category.includes("Shoes")) return "👟";
        if (category === "Accessories") return "🎒";
        return "💪";
    }

    window.toggleProductCompare = function (productId, isChecked) {
        if (isChecked) {
            state.selectedProductIdsForCompare.add(productId);
        } else {
            state.selectedProductIdsForCompare.delete(productId);
        }
        const count = state.selectedProductIdsForCompare.size;
        compareCount.textContent = count;
        compareSelectedBtn.style.display = count >= 2 ? "inline-block" : "none";
    };

    window.showWhyProductScore = async function (productId) {
        try {
            const res = await fetch("/api/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: `Why is product ID ${productId} recommended? Show score breakdown.` }),
            });
            const data = await res.json();
            whyModalBody.innerHTML = `
                <div style="font-size: 0.85rem; line-height: 1.5;">
                    ${formatResponse(data.response)}
                </div>
            `;
            whyModal.style.display = "flex";
        } catch (e) {
            showToast("Failed to fetch recommendation breakdown", "error");
        }
    };

    async function executeComparison() {
        const ids = Array.from(state.selectedProductIdsForCompare);
        if (ids.length < 2) return;

        try {
            const res = await fetch("/api/products/compare", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ product_ids: ids }),
            });
            const data = await res.json();

            const rowsHtml = (data.products || []).map((p) => `
                <tr>
                    <td><strong>${escapeHtml(p.name)}</strong></td>
                    <td style="color: var(--accent); font-weight: 700;">₹${p.price.toLocaleString("en-IN")}</td>
                    <td>★ ${p.rating} (${p.rating_count} reviews)</td>
                    <td>${p.in_stock ? `<span style="color: var(--success);">✓ In Stock (${p.stock})</span>` : '<span style="color: var(--danger);">Out of Stock</span>'}</td>
                    <td><span class="badge-subtle">${escapeHtml(p.best_for)}</span></td>
                    <td><button class="btn-primary-sm" onclick="window.addToCart(${p.id}, 'DIRECT')">Add</button></td>
                </tr>
            `).join("");

            compareModalBody.innerHTML = `
                <div style="margin-bottom: 1rem; padding: 0.75rem; background: var(--bg-input); border-radius: 8px; font-size: 0.82rem;">
                    💡 <strong>Summary:</strong> ${escapeHtml(data.summary)}
                </div>
                <div class="table-responsive">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Product</th>
                                <th>Price</th>
                                <th>Rating</th>
                                <th>Availability</th>
                                <th>Best Suited For</th>
                                <th>Action</th>
                            </tr>
                        </thead>
                        <tbody>${rowsHtml}</tbody>
                    </table>
                </div>
            `;
            compareModal.style.display = "flex";
        } catch (e) {
            showToast("Product comparison failed", "error");
        }
    }

    // ─── Cart Operations ────────────────────────────────────────────
    async function loadCart() {
        try {
            const res = await fetch("/api/cart");
            const data = await res.json();
            state.cart = data;
            renderCart();
        } catch (e) {
            console.error("Failed to load cart:", e);
        }
    }

    function renderCart() {
        const { items, total, item_count } = state.cart;
        cartCount.textContent = item_count || 0;

        if (!items || items.length === 0) {
            cartItems.innerHTML = `
                <div class="empty-cart">
                    <span class="empty-icon">🛒</span>
                    <p>Your cart is empty</p>
                    <p class="text-muted">Chat with AI or click "Add to Cart"</p>
                </div>
            `;
            cartFooter.style.display = "none";
            return;
        }

        cartItems.innerHTML = items.map((item) => {
            const attrLabel = item.attribution === "AI_CROSS_SELL" ? "🔗 AI Cross-Sell" : (item.attribution === "AI_RECOMMENDED" ? "⚡ AI Recommended" : "");
            return `
                <div class="cart-item">
                    <div class="cart-item-header">
                        <div>
                            <div class="cart-item-name">${escapeHtml(item.name)}</div>
                            ${attrLabel ? `<div class="cart-item-attr">${attrLabel}</div>` : ""}
                        </div>
                        <button class="qty-btn" onclick="window.removeFromCart(${item.product_id})" title="Remove item" style="color: var(--danger);">✕</button>
                    </div>
                    <div class="cart-item-controls">
                        <div class="qty-control">
                            <button class="qty-btn" onclick="window.updateQty(${item.product_id}, ${item.quantity - 1})">−</button>
                            <span class="qty-val">${item.quantity}</span>
                            <button class="qty-btn" onclick="window.updateQty(${item.product_id}, ${item.quantity + 1})">+</button>
                        </div>
                        <div class="cart-item-price">₹${item.item_total.toLocaleString("en-IN")}</div>
                    </div>
                </div>
            `;
        }).join("");

        cartTotal.textContent = `₹${total.toLocaleString("en-IN")}`;
        cartFooter.style.display = "block";
    }

    window.addToCart = async function (productId, attribution = "DIRECT") {
        try {
            const res = await fetch("/api/cart/add", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ product_id: productId, quantity: 1, attribution }),
            });
            const data = await res.json();
            if (data.success) {
                showToast(`Added to cart!`, "success");
                await loadCart();
                await loadAudit("cart");
            } else {
                showToast(data.error || "Could not add to cart", "error");
            }
        } catch (e) {
            showToast("Failed to add to cart", "error");
        }
    };

    window.removeFromCart = async function (productId) {
        try {
            const res = await fetch("/api/cart/remove", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ product_id: productId }),
            });
            const data = await res.json();
            if (data.success) {
                await loadCart();
                await loadAudit("cart");
            }
        } catch (e) {
            showToast("Failed to remove item", "error");
        }
    };

    window.updateQty = async function (productId, newQty) {
        if (newQty < 1) return window.removeFromCart(productId);
        try {
            const res = await fetch("/api/cart/update", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ product_id: productId, quantity: newQty }),
            });
            const data = await res.json();
            if (data.success) {
                await loadCart();
            }
        } catch (e) {
            showToast("Failed to update quantity", "error");
        }
    };

    // ─── Customer AI Chat ───────────────────────────────────────────
    async function sendMessage(message) {
        if (!message.trim() || state.isLoading) return;

        state.isLoading = true;
        sendBtn.disabled = true;
        typingIndicator.style.display = "flex";

        appendMessage("user", message);

        try {
            const res = await fetch("/api/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message }),
            });
            const data = await res.json();

            appendMessage("assistant", data.response, data.tool_calls);
            updateAgentTrace(data.agent_trace || []);

            await loadCart();
            await loadAudit("all");

            if (data.payment_order) {
                showPaymentModal(data.payment_order);
            }
        } catch (e) {
            appendMessage("assistant", "Sorry, an unexpected connection error occurred. Please try again.");
            console.error("Chat error:", e);
        } finally {
            state.isLoading = false;
            sendBtn.disabled = false;
            typingIndicator.style.display = "none";
        }
    }

    window.sendSuggestedChat = function (msg) {
        chatInput.value = "";
        sendMessage(msg);
    };

    function appendMessage(role, text, toolCalls = []) {
        const div = document.createElement("div");
        div.className = `message ${role}`;

        const avatar = role === "user" ? "👤" : "🤖";
        let toolCallsHtml = "";
        if (toolCalls && toolCalls.length > 0) {
            toolCallsHtml = `
                <div class="tool-calls">
                    ${toolCalls.map((tc) => `
                        <div class="tool-call">
                            <span>⚡ <strong>${escapeHtml(tc.tool)}</strong></span>
                            <span>→ ${escapeHtml(tc.result_summary)}</span>
                        </div>
                    `).join("")}
                </div>
            `;
        }

        div.innerHTML = `
            <div class="message-avatar">${avatar}</div>
            <div class="message-content">
                ${formatResponse(text)}
                ${toolCallsHtml}
            </div>
        `;
        chatMessages.appendChild(div);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function formatResponse(text) {
        if (!text) return "<p>...</p>";
        let html = text
            .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
            .replace(/\*(.*?)\*/g, "<em>$1</em>")
            .replace(/`(.*?)`/g, "<code>$1</code>")
            .replace(/₹(\d[\d,]*\.?\d*)/g, "<strong>₹$1</strong>");

        const paragraphs = html.split(/\n\n+/).filter((p) => p.trim());
        if (paragraphs.length > 1) {
            return paragraphs.map((p) => `<p>${p.replace(/\n/g, "<br>")}</p>`).join("");
        }
        return `<p>${html.replace(/\n/g, "<br>")}</p>`;
    }

    function updateAgentTrace(traces) {
        if (!traces || traces.length === 0) return;
        traceList.innerHTML = traces.map((t) => `
            <div class="trace-item">
                <div class="trace-intent">[${escapeHtml(t.intent)}]</div>
                <div>Tool: <span class="trace-tool">${escapeHtml(t.tool)}</span></div>
                <div style="color: var(--text-muted);">Result: ${escapeHtml(t.summary)}</div>
            </div>
        `).join("");
    }

    // ─── Payment Flow & 14-Point Payment Guard ──────────────────────
    async function handleCheckout() {
        try {
            const res = await fetch("/api/payment/create-order", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
            });
            const data = await res.json();

            if (data.blocked) {
                showGuardBlockModal(data);
                return;
            }

            if (data.error) {
                showToast(data.error, "error");
                return;
            }

            if (data.success) {
                showPaymentModal(data);
            }
        } catch (e) {
            showToast("Checkout preparation failed", "error");
        }
        await loadAudit("payment");
    }

    function showPaymentModal(orderData) {
        const isRealTest = orderData.mode === "razorpay_test" || orderData.mode === "test";
        const cart = orderData.cart || state.cart;

        const itemsHtml = (cart.items || []).map((item) => `
            <div style="display: flex; justify-content: space-between; font-size: 0.82rem; padding: 0.35rem 0; border-bottom: 1px solid rgba(255,255,255,0.04);">
                <span>${escapeHtml(item.name)} (x${item.quantity})</span>
                <span style="font-weight: 600;">₹${(item.line_total || item.item_total || 0).toLocaleString("en-IN")}</span>
            </div>
        `).join("");

        paymentModalTitle.textContent = isRealTest ? "Razorpay Test Checkout" : "Demo Simulated Checkout";
        paymentModalBody.innerHTML = `
            <div class="mode-badge ${orderData.mode}" style="margin-bottom: 0.5rem; justify-content: center;">
                ${isRealTest ? "🧪 Razorpay Test Mode Active" : "⚠️ Demo Mode — Simulated Payment Only"}
            </div>
            <div style="background: var(--bg-input); padding: 0.85rem; border-radius: 8px;">
                ${itemsHtml}
                <div style="display: flex; justify-content: space-between; font-size: 1rem; font-weight: 800; margin-top: 0.5rem; padding-top: 0.5rem; border-top: 1px solid var(--border-color);">
                    <span>Total Payable</span>
                    <span style="color: var(--accent);">₹${orderData.amount.toLocaleString("en-IN")}</span>
                </div>
            </div>
            <div style="font-size: 0.72rem; color: var(--text-muted); line-height: 1.4;">
                🛡️ All 14 Payment Guard safety invariants verified on server prior to checkout creation.
            </div>
            <button class="btn-primary" id="btnExecutePay" style="width: 100%; font-size: 0.9rem;">
                ${isRealTest ? `Pay ₹${orderData.amount.toLocaleString("en-IN")} (Test Mode)` : 'Complete Demo Payment'}
            </button>
        `;

        paymentModal.style.display = "flex";

        document.getElementById("btnExecutePay").addEventListener("click", () => {
            if (isRealTest && orderData.razorpay_key_id) {
                openRazorpayCheckout(orderData);
            } else {
                completeDemoPayment(orderData);
            }
        });
    }

    function openRazorpayCheckout(orderData) {
        const options = {
            key: orderData.razorpay_key_id,
            amount: orderData.amount_paise,
            currency: "INR",
            name: "PayPilot AI",
            description: "Agentic Commerce Test Transaction",
            order_id: orderData.razorpay_order_id,
            handler: async function (response) {
                await verifyPayment({
                    razorpay_order_id: response.razorpay_order_id,
                    razorpay_payment_id: response.razorpay_payment_id,
                    razorpay_signature: response.razorpay_signature,
                    internal_order_id: orderData.internal_order_id,
                    is_demo: false,
                });
            },
            prefill: {
                name: "Test Customer",
                email: "test.customer@paypilot.ai",
            },
            theme: { color: "#f59e0b" },
            modal: {
                ondismiss: function () {
                    showToast("Checkout dismissed by user.", "warning");
                },
            },
        };

        try {
            const rzp = new Razorpay(options);
            rzp.on("payment.failed", async function (response) {
                console.warn("[PayPilot] Razorpay payment.failed event received:", response.error);
                await reportPaymentFailure({
                    internal_order_id: orderData.internal_order_id,
                    razorpay_order_id: orderData.razorpay_order_id,
                    error_code: response.error ? response.error.code : "PAYMENT_FAILED",
                    error_description: response.error ? response.error.description : "Payment could not be completed",
                    error_source: response.error ? response.error.source : "bank",
                    error_step: response.error ? response.error.step : "payment_authorization",
                    error_reason: response.error ? response.error.reason : "payment_failed",
                    payment_id: (response.error && response.error.metadata) ? response.error.metadata.payment_id : "",
                });
            });
            rzp.open();
            paymentModal.style.display = "none";
        } catch (e) {
            showToast("Failed to initialize Razorpay modal", "error");
        }
    }

    async function reportPaymentFailure(payload) {
        try {
            const res = await fetch("/api/payment/failed", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            showToast(`Payment Failed: ${payload.error_description || "Declined by bank"}`, "error");
            await loadAudit("payment");
        } catch (e) {
            console.error("Failed to report payment failure:", e);
            showToast("Payment failed", "error");
        }
    }

    async function completeDemoPayment(orderData) {
        await verifyPayment({
            razorpay_order_id: orderData.razorpay_order_id,
            razorpay_payment_id: `demo_pay_${Date.now()}`,
            razorpay_signature: "demo_simulated_sig",
            internal_order_id: orderData.internal_order_id,
            is_demo: true,
        });
    }

    async function verifyPayment(payload) {
        try {
            const res = await fetch("/api/payment/verify", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            paymentModal.style.display = "none";

            if (data.verified) {
                showOrderReceiptModal(data);
                await loadCart();
            } else {
                showToast(data.error || "Payment verification failed", "error");
            }
        } catch (e) {
            showToast("Error during payment verification", "error");
        }
        await loadAudit("payment");
    }

    function showOrderReceiptModal(data) {
        const isReal = data.mode === "razorpay_test";
        paymentModalTitle.textContent = "✅ Order Confirmed";
        paymentModalBody.innerHTML = `
            <div style="text-align: center; padding: 1rem 0;">
                <div style="font-size: 3rem; margin-bottom: 0.5rem;">🎉</div>
                <h3 style="font-size: 1.15rem; font-weight: 800; color: var(--success);">
                    ${isReal ? "Razorpay Test Payment Verified!" : "Demo Payment Completed!"}
                </h3>
                <p style="font-size: 0.78rem; color: var(--text-secondary); margin-top: 0.35rem;">
                    Internal Order ID: <strong style="color: var(--text-primary); font-family: var(--font-mono);">${escapeHtml(data.order_id)}</strong>
                </p>
                <div class="mode-badge ${data.mode}" style="margin: 0.75rem auto; width: fit-content;">
                    ${isReal ? "RAZORPAY TEST TRANSACTION" : "SIMULATED TRANSACTION — NO REAL CHARGE"}
                </div>
                <div style="background: var(--bg-input); padding: 0.85rem; border-radius: 8px; font-size: 0.78rem; text-align: left; margin-top: 1rem;">
                    <div>✓ Payment Signature Verified Server-Side</div>
                    <div>✓ Order State Updated: <strong>PAID</strong></div>
                    <div>✓ Atomic Inventory Stock Reduced</div>
                    <div>✓ Immutable Audit Event Recorded</div>
                </div>
            </div>
        `;
        paymentModal.style.display = "flex";
    }

    // ─── Safety Demo (Mismatch Defense) ─────────────────────────────
    async function testPaymentMismatch() {
        try {
            const res = await fetch("/api/demo/payment-mismatch", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
            });
            const data = await res.json();

            if (data.error) {
                showToast(data.error, "warning");
                return;
            }
            showGuardBlockModal(data);
        } catch (e) {
            showToast("Safety demo test failed", "error");
        }
        await loadAudit("safety");
    }

    function showGuardBlockModal(data) {
        const checksHtml = (data.checks || []).map((c) => `
            <div class="guard-check-row ${c.passed ? 'passed' : 'failed'}">
                <span class="guard-check-name">${escapeHtml(c.name || c.check)}</span>
                <span class="guard-check-status ${c.passed ? 'passed' : 'failed'}">${c.passed ? '✓ PASSED' : '✗ BLOCKED'}</span>
            </div>
        `).join("");

        guardModalBody.innerHTML = `
            <div style="text-align: center;">
                <div style="font-size: 2.5rem; margin-bottom: 0.25rem;">🛡️</div>
                <h3 style="color: var(--danger); font-size: 1.1rem; font-weight: 800;">${data.title || "PAYMENT BLOCKED"}</h3>
                <p style="font-size: 0.78rem; color: var(--text-secondary); margin-top: 0.25rem;">
                    ${escapeHtml(data.reason || data.message)}
                </p>
            </div>
            <div class="guard-amounts-box">
                <div>
                    <div class="guard-amount-label">Authoritative Server Total</div>
                    <div class="guard-amount-val expected">₹${(data.expected_amount || data.calculated_amount || 0).toLocaleString("en-IN")}</div>
                </div>
                <div>
                    <div class="guard-amount-label">Attempted Manipulated Amount</div>
                    <div class="guard-amount-val attempted">₹${(data.attempted_amount || data.requested_amount || 0).toLocaleString("en-IN")}</div>
                </div>
            </div>
            <div style="font-size: 0.75rem; font-weight: 700; color: var(--text-secondary);">
                14-Point Deterministic Safety Checks:
            </div>
            <div class="guard-checks-grid">${checksHtml}</div>
        `;
        guardModal.style.display = "flex";
    }

    // ─── Audit Trail Stream ─────────────────────────────────────────
    async function loadAudit(category = "all") {
        state.activeAuditCategory = category;
        try {
            const res = await fetch(`/api/audit?category=${category}&limit=30`);
            const data = await res.json();
            renderAudit(data.events || [], data.stats || {});
        } catch (e) {
            console.error("Audit load error:", e);
        }
    }

    function renderAudit(events, stats) {
        $("#statTotal").textContent = `📋 ${stats.total_events || 0}`;
        $("#statSuccess").textContent = `✓ ${stats.successful || 0}`;
        $("#statBlocked").textContent = `🛡️ ${stats.blocked || 0}`;

        if (!events.length) {
            auditEvents.innerHTML = `<div class="empty-audit"><p class="text-muted">No audit events in this category yet...</p></div>`;
            return;
        }

        auditEvents.innerHTML = events.slice(0, 20).map((e) => {
            const time = e.timestamp ? new Date(e.timestamp).toLocaleTimeString() : "";
            const statusClass = (e.status || "SUCCESS").toLowerCase();
            return `
                <div class="audit-row ${statusClass}">
                    <span class="audit-time">${time}</span>
                    <span class="audit-action">${escapeHtml(e.action_type)}</span>
                    <span class="audit-desc" title="${escapeHtml(e.description)}">${escapeHtml(e.description)}</span>
                    <span class="audit-status ${statusClass}">${escapeHtml(e.status)}</span>
                    <span class="audit-risk">${escapeHtml(e.risk_level)}</span>
                </div>
            `;
        }).join("");
    }

    async function loadFullAudit() {
        const actor = auditActorFilter.value;
        const cat = auditCategoryFilter.value;
        try {
            const res = await fetch(`/api/audit?category=${cat}&limit=100`);
            const data = await res.json();
            let events = data.events || [];
            if (actor) {
                events = events.filter((e) => e.actor === actor);
            }

            fullAuditEvents.innerHTML = events.map((e) => {
                const time = e.timestamp ? new Date(e.timestamp).toLocaleString() : "";
                const statusClass = (e.status || "SUCCESS").toLowerCase();
                return `
                    <div class="audit-row ${statusClass}">
                        <span class="audit-time">${time}</span>
                        <span class="audit-action">[${escapeHtml(e.actor || 'SYS')}] ${escapeHtml(e.action_type)}</span>
                        <span class="audit-desc">${escapeHtml(e.description)}</span>
                        <span class="audit-status ${statusClass}">${escapeHtml(e.status)}</span>
                        <span class="audit-risk">${escapeHtml(e.risk_level)}</span>
                    </div>
                `;
            }).join("");
        } catch (e) {
            console.error("Full audit load error:", e);
        }
    }

    // ─── Merchant Dashboard & Intelligence ──────────────────────────
    async function loadMerchantDashboard() {
        await Promise.all([
            loadMerchantMetrics(),
            loadMerchantFunnel(),
            loadMerchantOpportunities(),
            loadMerchantCampaigns(),
            loadMerchantOrders(),
        ]);
    }

    async function loadMerchantMetrics() {
        try {
            const res = await fetch("/api/merchant/metrics");
            const { metrics } = await res.json();

            $("#kpiConversations").textContent = metrics.total_conversations;
            $("#kpiRevenue").textContent = `₹${metrics.total_test_revenue.toLocaleString("en-IN")}`;
            $("#kpiOrdersCount").textContent = `${metrics.verified_test_orders} verified orders`;
            $("#kpiAiRevenue").textContent = `₹${metrics.ai_attributed_revenue.toLocaleString("en-IN")}`;
            $("#kpiCrossSellRevenue").textContent = `₹${metrics.cross_sell_revenue.toLocaleString("en-IN")}`;
            $("#kpiCrossSellRate").textContent = `${metrics.cross_sell_acceptance_rate}% acceptance rate`;
            $("#kpiAov").textContent = `₹${metrics.average_order_value.toLocaleString("en-IN")}`;
            $("#kpiBlocked").textContent = metrics.blocked_payment_actions;

            // Update Attribution bars
            const total = metrics.total_test_revenue || 1;
            const directPct = Math.min(100, Math.round((metrics.direct_revenue / total) * 100));
            const aiPct = Math.min(100, Math.round((metrics.ai_attributed_revenue / total) * 100));
            const crossPct = Math.min(100, Math.round((metrics.cross_sell_revenue / total) * 100));

            $("#barDirect").style.width = `${directPct}%`;
            $("#valDirect").textContent = `₹${metrics.direct_revenue.toLocaleString("en-IN")} (${directPct}%)`;

            $("#barAi").style.width = `${aiPct}%`;
            $("#valAi").textContent = `₹${metrics.ai_attributed_revenue.toLocaleString("en-IN")} (${aiPct}%)`;

            $("#barCross").style.width = `${crossPct}%`;
            $("#valCross").textContent = `₹${metrics.cross_sell_revenue.toLocaleString("en-IN")} (${crossPct}%)`;
        } catch (e) {
            console.error("Merchant metrics error:", e);
        }
    }

    async function loadMerchantFunnel() {
        try {
            const res = await fetch("/api/merchant/funnel");
            const data = await res.json();
            const stages = data.stages || [];

            $("#funnelConversionRate").textContent = `${data.overall_conversion_rate}% Overall Conversion`;

            const maxCount = Math.max(...stages.map((s) => s.count), 1);
            $("#funnelContainer").innerHTML = stages.map((s) => {
                const widthPct = Math.max(8, Math.round((s.count / maxCount) * 100));
                return `
                    <div class="funnel-stage-row">
                        <div class="funnel-stage-meta">
                            <span>${s.icon} ${escapeHtml(s.stage)}</span>
                            <span><strong>${s.count}</strong> (${s.conversion_from_prev}%)</span>
                        </div>
                        <div class="funnel-bar-track">
                            <div class="funnel-bar-fill" style="width: ${widthPct}%;">${s.count > 0 ? s.count : ''}</div>
                        </div>
                    </div>
                `;
            }).join("");
        } catch (e) {
            console.error("Funnel load error:", e);
        }
    }

    async function loadMerchantOpportunities() {
        try {
            const res = await fetch("/api/merchant/opportunities");
            const data = await res.json();
            const opps = data.opportunities || [];

            if (!opps.length) {
                $("#opportunitiesList").innerHTML = `<div class="text-muted" style="font-size: 0.78rem;">No active alerts or opportunity gaps detected. Store operating smoothly!</div>`;
                return;
            }

            $("#opportunitiesList").innerHTML = opps.map((o) => `
                <div class="opp-card severity-${(o.severity || 'medium').toLowerCase()}">
                    <div class="opp-title">${escapeHtml(o.title)}</div>
                    <div class="opp-desc">${escapeHtml(o.description)}</div>
                    <div class="opp-action">🎯 Recommended Action: ${escapeHtml(o.suggested_action)}</div>
                </div>
            `).join("");
        } catch (e) {
            console.error("Opportunities error:", e);
        }
    }

    async function loadMerchantCampaigns() {
        try {
            const res = await fetch("/api/merchant/campaigns");
            const data = await res.json();
            const campaigns = data.campaigns || [];

            if (!campaigns.length) {
                $("#campaignsList").innerHTML = `<div class="text-muted" style="font-size: 0.78rem;">No AI campaigns created yet. Click "+ Draft New Campaign" above.</div>`;
                return;
            }

            $("#campaignsList").innerHTML = campaigns.map((c) => {
                const status = (c.status || "DRAFT").toLowerCase();
                return `
                    <div class="campaign-card">
                        <div class="camp-info">
                            <h4>${escapeHtml(c.name)} <span class="camp-status-badge ${status}">${c.status}</span></h4>
                            <p>${escapeHtml(c.goal)} — <strong>${c.discount_pct}% discount</strong></p>
                        </div>
                        <div>
                            ${status === 'draft' ? `<button class="btn-status-toggle" onclick="window.toggleCampaignStatus(${c.id}, 'ACTIVE')">Approve & Activate</button>` : ''}
                            ${status === 'active' ? `<button class="btn-status-toggle" onclick="window.toggleCampaignStatus(${c.id}, 'PAUSED')">Pause</button>` : ''}
                            ${status === 'paused' ? `<button class="btn-status-toggle" onclick="window.toggleCampaignStatus(${c.id}, 'ACTIVE')">Resume</button>` : ''}
                        </div>
                    </div>
                `;
            }).join("");
        } catch (e) {
            console.error("Campaigns load error:", e);
        }
    }

    window.toggleCampaignStatus = async function (campaignId, newStatus) {
        try {
            const res = await fetch(`/api/merchant/campaigns/${campaignId}/status`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ status: newStatus }),
            });
            const data = await res.json();
            if (data.success) {
                showToast(`Campaign status updated to ${newStatus}`, "success");
                await loadMerchantCampaigns();
            }
        } catch (e) {
            showToast("Failed to update campaign", "error");
        }
    };

    window.askMerchantInsight = async function (question) {
        merchantInsightResponse.innerHTML = `<span class="text-muted">Analyzing real database transactions & revenue metrics...</span>`;
        try {
            const res = await fetch("/api/merchant/insights", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ question }),
            });
            const data = await res.json();
            merchantInsightResponse.innerHTML = `
                <div style="color: var(--accent); font-weight: 700; margin-bottom: 0.25rem;">📊 Q: "${escapeHtml(question)}"</div>
                <div>${escapeHtml(data.answer)}</div>
            `;
        } catch (e) {
            merchantInsightResponse.innerHTML = `<span style="color: var(--danger);">Failed to query merchant insights.</span>`;
        }
    };

    async function loadMerchantOrders() {
        try {
            const res = await fetch("/api/merchant/orders");
            const data = await res.json();
            const orders = data.orders || [];

            if (!orders.length) {
                $("#ordersTableBody").innerHTML = `<tr><td colspan="7" class="text-center text-muted">No orders recorded yet.</td></tr>`;
                return;
            }

            $("#ordersTableBody").innerHTML = orders.map((o) => {
                const itemsSummary = (o.items || []).map((i) => `${i.product_name} (x${i.quantity})`).join(", ");
                const time = o.created_at ? new Date(o.created_at).toLocaleString() : "";
                return `
                    <tr>
                        <td style="font-family: var(--font-mono); font-weight: 600;">${escapeHtml(o.internal_order_id)}</td>
                        <td style="font-family: var(--font-mono); color: var(--text-muted);">${escapeHtml(o.razorpay_order_id || 'N/A')}</td>
                        <td><span class="mode-badge ${o.payment_mode}">${escapeHtml(o.payment_mode)}</span></td>
                        <td><span class="audit-status ${(o.status || '').toLowerCase()}">${escapeHtml(o.status)}</span></td>
                        <td style="font-weight: 700; color: var(--accent);">₹${o.amount.toLocaleString("en-IN")}</td>
                        <td style="color: var(--text-muted);">${time}</td>
                        <td style="max-width: 200px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" title="${escapeHtml(itemsSummary)}">${escapeHtml(itemsSummary)}</td>
                    </tr>
                `;
            }).join("");
        } catch (e) {
            console.error("Orders load error:", e);
        }
    }

    // ─── Event Bindings ─────────────────────────────────────────────
    function bindShopEvents() {
        chatForm.addEventListener("submit", (e) => {
            e.preventDefault();
            const msg = chatInput.value.trim();
            if (msg) {
                chatInput.value = "";
                sendMessage(msg);
            }
        });

        clearChatBtn.addEventListener("click", () => {
            chatMessages.innerHTML = `
                <div class="message assistant">
                    <div class="message-avatar">🤖</div>
                    <div class="message-content">
                        <p>Chat cleared! How can I help you find fitness gear?</p>
                    </div>
                </div>
            `;
        });

        toggleTraceBtn.addEventListener("click", () => {
            const isVisible = agentTraceBox.style.display !== "none";
            agentTraceBox.style.display = isVisible ? "none" : "block";
        });

        closeTraceBtn.addEventListener("click", () => {
            agentTraceBox.style.display = "none";
        });

        productSearchInput.addEventListener("input", debounce(loadProducts, 300));
        categoryFilter.addEventListener("change", loadProducts);
        sortFilter.addEventListener("change", loadProducts);

        compareSelectedBtn.addEventListener("click", executeComparison);
        checkoutBtn.addEventListener("click", handleCheckout);
        demoMismatchBtn.addEventListener("click", testPaymentMismatch);

        auditFilterChips.forEach((chip) => {
            chip.addEventListener("click", () => {
                auditFilterChips.forEach((c) => c.classList.remove("active"));
                chip.classList.add("active");
                loadAudit(chip.dataset.cat);
            });
        });
    }

    function bindMerchantEvents() {
        refreshMerchantBtn.addEventListener("click", loadMerchantDashboard);

        exportOrdersBtn.addEventListener("click", () => {
            window.location.href = "/api/merchant/export/orders";
        });

        exportAuditBtn.addEventListener("click", () => {
            window.location.href = "/api/merchant/export/audit";
        });

        openCreateCampaignBtn.addEventListener("click", () => {
            createCampaignModal.style.display = "flex";
        });

        createCampaignForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const payload = {
                name: $("#campName").value.trim(),
                goal: $("#campGoal").value.trim(),
                target_category: $("#campCategory").value,
                offer_type: $("#campOfferType").value,
                discount_pct: parseFloat($("#campDiscount").value),
            };

            try {
                const res = await fetch("/api/merchant/campaigns", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload),
                });
                const data = await res.json();
                if (data.success) {
                    showToast("New campaign draft created!", "success");
                    createCampaignModal.style.display = "none";
                    createCampaignForm.reset();
                    await loadMerchantCampaigns();
                } else {
                    showToast(data.error || "Failed to create campaign", "error");
                }
            } catch (err) {
                showToast("Failed to create campaign", "error");
            }
        });

        merchantAskForm.addEventListener("submit", (e) => {
            e.preventDefault();
            const q = merchantAskInput.value.trim();
            if (q) {
                merchantAskInput.value = "";
                window.askMerchantInsight(q);
            }
        });

        auditActorFilter.addEventListener("change", loadFullAudit);
        auditCategoryFilter.addEventListener("change", loadFullAudit);
    }

    function bindModals() {
        closePaymentModal.addEventListener("click", () => { paymentModal.style.display = "none"; });
        closeGuardModal.addEventListener("click", () => { guardModal.style.display = "none"; });
        closeCompareModal.addEventListener("click", () => { compareModal.style.display = "none"; });
        closeWhyModal.addEventListener("click", () => { whyModal.style.display = "none"; });
        closeCreateCampaignModal.addEventListener("click", () => { createCampaignModal.style.display = "none"; });

        [paymentModal, guardModal, compareModal, whyModal, createCampaignModal].forEach((m) => {
            m.addEventListener("click", (e) => {
                if (e.target === m) m.style.display = "none";
            });
        });
    }

    // ─── Utilities ──────────────────────────────────────────────────
    function escapeHtml(str) {
        if (!str) return "";
        const div = document.createElement("div");
        div.textContent = String(str);
        return div.innerHTML;
    }

    function debounce(func, wait) {
        let timeout;
        return function (...args) {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    }

    function showToast(message, type = "info") {
        const toast = document.createElement("div");
        toast.style.cssText = `
            position: fixed; bottom: 20px; right: 20px; z-index: 9999;
            padding: 0.75rem 1.25rem; border-radius: 8px;
            font-family: var(--font); font-size: 0.82rem; font-weight: 600;
            animation: fadeInUp 0.25s ease;
            box-shadow: 0 4px 20px rgba(0,0,0,0.5);
        `;

        const colors = {
            info: "background: #1e3a5f; color: #93c5fd; border: 1px solid rgba(59,130,246,0.4);",
            error: "background: #3b1111; color: #fca5a5; border: 1px solid rgba(239,68,68,0.4);",
            warning: "background: #3b2e11; color: #fde68a; border: 1px solid rgba(245,158,11,0.4);",
            success: "background: #113b1e; color: #86efac; border: 1px solid rgba(34,197,94,0.4);",
        };

        toast.style.cssText += colors[type] || colors.info;
        toast.textContent = message;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = "0";
            toast.style.transition = "opacity 0.3s";
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    // ─── Start App ──────────────────────────────────────────────────
    document.addEventListener("DOMContentLoaded", init);
})();
