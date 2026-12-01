/**
 * Modul interaktivitas sisi pelanggan SudutKafe.
 * Menangani filter kategori, pencarian katalog, pembaruan keranjang via API,
 * dan sinkronisasi ketersediaan stok secara real-time.
 */
document.addEventListener("DOMContentLoaded", () => {
  const formatRupiah = (angka) => {
    return "Rp" + Number(angka || 0).toLocaleString("id-ID");
  };

  const showAlert = (boxId, msg) => {
    const box = document.getElementById(boxId);
    if (!box) return;
    box.textContent = msg;
    box.classList.remove("d-none");
    setTimeout(() => box.classList.add("d-none"), 4000);
  };

  // Filter kategori dan pencarian kata kunci pada halaman katalog menu
  const catPills = document.querySelectorAll(".cat-pill");
  const searchInput = document.getElementById("menuSearchInput");
  const menuCols = document.querySelectorAll(".menu-item-col");
  const categorySections = document.querySelectorAll(".menu-category-section");
  const emptyState = document.getElementById("emptySearchState");
  let activeCategory = "all";

  const applyFilters = () => {
    if (!menuCols.length) return;
    const keyword = (searchInput?.value || "").trim().toLowerCase();
    let totalVisible = 0;

    menuCols.forEach((col) => {
      const name = col.dataset.name || "";
      const cat = col.dataset.category || "";
      const matchCat = activeCategory === "all" || cat === activeCategory;
      const matchSearch = !keyword || name.includes(keyword);
      const show = matchCat && matchSearch;
      col.classList.toggle("d-none", !show);
      if (show) totalVisible++;
    });

    categorySections.forEach((sec) => {
      const visibleInSec = sec.querySelectorAll(".menu-item-col:not(.d-none)").length;
      sec.classList.toggle("d-none", visibleInSec === 0);
    });

    if (emptyState) {
      emptyState.classList.toggle("d-none", totalVisible > 0);
    }
  };

  catPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      catPills.forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      activeCategory = pill.dataset.category;
      applyFilters();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", applyFilters);
  }

  // --- Update Keranjang (Halaman Menu) ---
  const updateMenuButtons = async (idMenu, action) => {
    try {
      const res = await fetch("/api/cart/update", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id_menu: idMenu, action }),
      });
      const data = await res.json();

      if (!res.ok || !data.success) {
        showAlert("stockAlertBox", data.message || "Stok tidak mencukupi.");
        syncMenuStock();
        return;
      }

      const qtyEl = document.getElementById(`qty-${idMenu}`);
      if (qtyEl) qtyEl.textContent = data.kuantitas;

      const card = document.querySelector(`.menu-card[data-menu-id="${idMenu}"]`);
      if (card) {
        const minusBtn = card.querySelector('.qty-btn[data-action="sub"]');
        if (minusBtn) minusBtn.disabled = data.kuantitas <= 0;
      }

      const headerBadge = document.getElementById("headerCartBadge");
      const floatingBar = document.getElementById("floatingCheckoutBar");
      const floatingQty = document.getElementById("floatingQty");
      const floatingTotal = document.getElementById("floatingTotal");

      if (headerBadge) {
        headerBadge.textContent = data.total_qty;
        headerBadge.classList.toggle("d-none", data.total_qty <= 0);
      }
      if (floatingBar) {
        floatingBar.classList.toggle("d-none", data.total_qty <= 0);
      }
      if (floatingQty) floatingQty.textContent = data.total_qty;
      if (floatingTotal) floatingTotal.textContent = formatRupiah(data.subtotal);
    } catch (e) {
      showAlert("stockAlertBox", "Gagal memperbarui keranjang. Periksa koneksi internet.");
    }
  };

  document.querySelectorAll(".menu-card .qty-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      updateMenuButtons(btn.dataset.id, btn.dataset.action);
    });
  });

  // --- Sinkronisasi Stok Real-time (SRS 6.2: maks 5 detik) ---
  const syncMenuStock = async () => {
    if (!document.getElementById("menuCatalogContainer")) return;
    try {
      const res = await fetch("/api/menu/stock");
      if (!res.ok) return;
      const data = await res.json();
      (data.menus || []).forEach((m) => {
        const card = document.querySelector(`.menu-card[data-menu-id="${m.id_menu}"]`);
        if (!card) return;
        const soldOutBadge = card.querySelector(".badge-soldout");
        const plusBtn = card.querySelector('.qty-btn[data-action="add"]');
        const isSoldOut = !m.is_available;

        card.classList.toggle("sold-out", isSoldOut);
        if (soldOutBadge) soldOutBadge.classList.toggle("d-none", !isSoldOut);
        if (plusBtn) plusBtn.disabled = isSoldOut;
      });
    } catch (e) {
      // abaikan error polling sementara
    }
  };

  if (document.getElementById("menuCatalogContainer")) {
    setInterval(syncMenuStock, 4000);
  }

  // --- Update Keranjang (Halaman Cart) ---
  document.querySelectorAll(".cart-qty-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idMenu = btn.dataset.id;
      const action = btn.dataset.action;
      try {
        const res = await fetch("/api/cart/update", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id_menu: idMenu, action }),
        });
        const data = await res.json();
        if (!res.ok || !data.success) {
          showAlert("cartAlertBox", data.message || "Stok tidak mencukupi.");
          return;
        }

        if (data.kuantitas <= 0 || data.total_qty <= 0) {
          window.location.reload();
          return;
        }

        const qtyEl = document.getElementById(`cart-qty-${idMenu}`);
        if (qtyEl) qtyEl.textContent = data.kuantitas;

        const totalQtyLabel = document.getElementById("cartTotalQtyLabel");
        const summaryQty = document.getElementById("summaryQty");
        const summarySubtotal = document.getElementById("summarySubtotal");
        const summaryFee = document.getElementById("summaryFee");
        const summaryTotal = document.getElementById("summaryTotal");
        const footerTotal = document.getElementById("footerTotal");

        if (totalQtyLabel) totalQtyLabel.textContent = data.total_qty;
        if (summaryQty) summaryQty.textContent = data.total_qty;
        if (summarySubtotal) summarySubtotal.textContent = formatRupiah(data.subtotal);
        if (summaryFee) summaryFee.textContent = formatRupiah(data.biaya_lainnya);
        if (summaryTotal) summaryTotal.textContent = formatRupiah(data.total_bayar);
        if (footerTotal) footerTotal.textContent = formatRupiah(data.total_bayar);
      } catch (e) {
        showAlert("cartAlertBox", "Gagal memperbarui keranjang.");
      }
    });
  });
});

